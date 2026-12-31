"""Vytvoření a ověření jednoho souboru zálohy.

Archiv je ZIP bez komprese: ``soupis.json``, ``databaze.sqlite3`` a
``prilohy/…``. Fotografie a PDF se dál nezmenší a bez komprese nemůže být
rozbalený obsah větší než samotný soubor.

Každá položka je šifrovaná standardem WinZip AES-256 (AE-2). Názvy položek
a jejich velikosti ZIP nešifruje; nesou jen náhodné klíče souborů.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import struct
import tempfile
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO

import pyzipper
from django.conf import settings
from django.utils import timezone
from pyzipper.zipfile_aes import AESZipInfo

from materials.choices import FileStatus
from materials.storage import ProtectedStorageError, blob_relative_name

from .common import (
    CHUNK_SIZE,
    BackupError,
    DataPaths,
    backup_lock,
    check_target,
    create_private_file,
    flush_to_disk,
    make_private_dir,
    require_space,
    same_device,
    storage_error,
    sync_directory,
)
from .keys import BackupKey, load_key

FORMAT_NAME = "stemma-zaloha"
FORMAT_VERSION = 2
MANIFEST_NAME = "soupis.json"
DATABASE_NAME = "databaze.sqlite3"
ATTACHMENT_PREFIX = "prilohy/"
BACKUP_NAME_PATTERN = re.compile(
    r"stemma-(\d{4}-\d{2}-\d{2}_\d{6})\.zip"
)
_BLOB_PATTERN = re.compile(
    r"prilohy/vaults/[1-9][0-9]{0,18}/([0-9a-f]{2})/([0-9a-f]{64})"
)
_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
_MAXIMUM_MANIFEST_SIZE = 64 * 1024 * 1024
_TEMPORARY_PREFIX = ".stemma-"
_TEMPORARY_SUFFIX = ".cast"
_STALE_TEMPORARY_AGE = timedelta(hours=24)
_DATABASE_WAIT_SECONDS = 60
_AES_256 = 3
_AE_2 = 2
# Sůl, ověření hesla a kontrolní kód kolem obsahu každé položky.
_AES_OVERHEAD = 16 + 2 + 10


class _AttachmentVanished(Exception):
    def __init__(self, attachment_id: int) -> None:
        super().__init__()
        self.attachment_id = attachment_id


@dataclass(frozen=True, slots=True)
class ArchiveFile:
    path: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class Manifest:
    created_at: datetime
    app_commit: str
    migrations: frozenset[tuple[str, str]]
    files: dict[str, ArchiveFile]

    @property
    def attachment_count(self) -> int:
        return len(self.files) - 1

    @property
    def total_size(self) -> int:
        return sum(item.size for item in self.files.values())


@dataclass(frozen=True, slots=True)
class VerifiedBackup:
    """Záloha, jejíž obsah byl celý přečtený z cíle."""

    path: Path
    size: int
    sha256: str
    manifest: Manifest

    @property
    def name(self) -> str:
        return self.path.name


@dataclass(frozen=True, slots=True)
class _AttachmentRow:
    id: int
    path: str
    size: int
    sha256: str
    required: bool


# --- vytvoření -----------------------------------------------------------


def create_backup(
    *,
    target: Path | None,
    paths: DataPaths | None = None,
) -> VerifiedBackup:
    """Vytvoř a ověř zálohu ve složce se značkou."""

    paths = paths or DataPaths.from_settings()
    key = load_key()
    target = check_target(target)
    with translated_errors(), backup_lock(paths.work):
        return _create_with_retry(paths, target, key)


def create_download(
    *,
    paths: DataPaths | None = None,
) -> tuple[VerifiedBackup, BinaryIO]:
    """Vytvoř dočasnou zálohu a vrať ji otevřenou ke čtení.

    Soubor se otevírá ještě pod zámkem, aby ho nestihl uklidit další běh.
    """

    paths = paths or DataPaths.from_settings()
    key = load_key()
    with translated_errors(), backup_lock(paths.work):
        folder = paths.work / "stazeni"
        make_private_dir(folder)
        backup = _create_with_retry(paths, folder, key)
        return backup, open(backup.path, "rb")


@contextmanager
def translated_errors() -> Iterator[None]:
    """Nepusť ven cesty ani názvy z chyb nižších vrstev."""

    try:
        yield
    except OSError as error:
        raise storage_error(error) from None
    except sqlite3.Error:
        raise BackupError(
            "Databázi se nepodařilo přečíst.", "database_failed"
        ) from None


def _create_with_retry(
    paths: DataPaths, target: Path, key: BackupKey
) -> VerifiedBackup:
    _remove_leftovers(paths.work, target)
    try:
        return _create(paths, target, key)
    except _AttachmentVanished:
        pass
    try:
        return _create(paths, target, key)
    except _AttachmentVanished as error:
        raise BackupError(
            f"Soubor přílohy č. {error.attachment_id} na disku chybí.",
            "attachment_missing",
        ) from None


def _remove_leftovers(work: Path, target: Path) -> None:
    """Ukliď zbytky spadlých běhů. Hotové zálohy v cíli se nemažou nikdy."""

    leftovers = [
        *work.glob(f"{_TEMPORARY_PREFIX}*"),
        *(work / "stazeni").glob("*"),
    ]
    oldest = time.time() - _STALE_TEMPORARY_AGE.total_seconds()
    for path in target.glob(f"{_TEMPORARY_PREFIX}*{_TEMPORARY_SUFFIX}"):
        # Tutéž složku může používat i jiná instalace.
        if path.stat().st_mtime < oldest:
            leftovers.append(path)
    for path in leftovers:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            remove_quietly(path)


def remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _create(
    paths: DataPaths, target: Path, key: BackupKey
) -> VerifiedBackup:
    if not paths.database.is_file():
        raise BackupError("Databáze neexistuje.", "database_missing")
    require_space(paths.work, 2 * _database_size(paths.database))
    with tempfile.TemporaryDirectory(
        prefix=_TEMPORARY_PREFIX, dir=paths.work
    ) as folder:
        snapshot = Path(folder) / DATABASE_NAME
        _copy_database(paths.database, snapshot)
        with closing(_open_database(snapshot)) as database:
            attachments = _read_attachments(database)
            migrations = _read_migrations(database)
        needed = snapshot.stat().st_size + sum(
            row.size + 512 for row in attachments
        )
        if same_device(target, paths.work):
            needed += snapshot.stat().st_size
        require_space(target, needed)

        created_at, final = _free_name(target)
        temporary = target / f".{final.name}{_TEMPORARY_SUFFIX}"
        try:
            with create_private_file(temporary) as handle:
                _write_archive(
                    handle=handle,
                    created_at=created_at,
                    snapshot=snapshot,
                    attachments=attachments,
                    migrations=migrations,
                    root=paths.attachments,
                    key=key,
                )
                flush_to_disk(handle)
            verified = verify_backup(temporary, work=paths.work, key=key)
            os.rename(temporary, final)
        except BaseException:
            remove_quietly(temporary)
            raise
        sync_directory(target)
    return VerifiedBackup(
        path=final,
        size=verified.size,
        sha256=verified.sha256,
        manifest=verified.manifest,
    )


def _database_size(database: Path) -> int:
    size = database.stat().st_size
    try:
        size += Path(f"{database}-wal").stat().st_size
    except FileNotFoundError:
        pass
    return size


def _free_name(target: Path) -> tuple[datetime, Path]:
    """Název nese sekundy; obsazený se nikdy nepřepíše."""

    while True:
        created_at = timezone.localtime().replace(microsecond=0)
        final = target / f"stemma-{created_at:%Y-%m-%d_%H%M%S}.zip"
        if not final.exists():
            return created_at, final
        time.sleep(0.2)


def _copy_database(source: Path, destination: Path) -> None:
    """Konzistentní kopie přes SQLite Backup API, i za běhu aplikace."""

    deadline = time.monotonic() + _DATABASE_WAIT_SECONDS

    def give_up(status: int, _remaining: int, _total: int) -> None:
        # Backup API by na trvale zamčenou databázi čekalo donekonečna.
        if status != sqlite3.SQLITE_DONE and time.monotonic() > deadline:
            raise BackupError(
                "Databáze je dlouho zamčená. Zkuste zálohu za chvíli znovu.",
                "database_locked",
            )

    # ``mode=rw`` na rozdíl od výchozího režimu chybějící soubor nezaloží.
    uri = f"{source.resolve().as_uri()}?mode=rw"
    create_private_file(destination).close()
    with (
        closing(sqlite3.connect(uri, uri=True, timeout=5)) as original,
        closing(sqlite3.connect(destination)) as copy,
    ):
        original.backup(copy, progress=give_up)
        # Kopie z WAL databáze by jinak potřebovala vedlejší soubory.
        copy.execute("PRAGMA journal_mode=DELETE")


def _open_database(path: Path) -> sqlite3.Connection:
    database = sqlite3.connect(
        f"{path.resolve().as_uri()}?mode=ro", uri=True
    )
    database.execute("PRAGMA trusted_schema=OFF")
    return database


def _read_attachments(database: sqlite3.Connection) -> list[_AttachmentRow]:
    rows = database.execute(
        "SELECT id, vault_id, storage_key, size_bytes, sha256, file_status "
        "FROM materials_attachment ORDER BY id"
    )
    result = []
    for pk, vault_id, storage_key, size, sha256, status in rows:
        required = status == FileStatus.AVAILABLE
        try:
            name = blob_relative_name(vault_id, storage_key)
        except ProtectedStorageError:
            if not required:
                continue
            raise BackupError(
                f"Příloha č. {pk} nemá platný odkaz na soubor.",
                "attachment_invalid",
            ) from None
        result.append(
            _AttachmentRow(
                id=pk,
                path=ATTACHMENT_PREFIX + name,
                size=size,
                sha256=sha256,
                required=required,
            )
        )
    return result


def _read_migrations(
    database: sqlite3.Connection,
) -> frozenset[tuple[str, str]]:
    return frozenset(
        (app, name)
        for app, name in database.execute(
            "SELECT app, name FROM django_migrations"
        )
    )


def _write_archive(
    *,
    handle: BinaryIO,
    created_at: datetime,
    snapshot: Path,
    attachments: list[_AttachmentRow],
    migrations: frozenset[tuple[str, str]],
    root: Path,
    key: BackupKey,
) -> None:
    files = []
    with pyzipper.AESZipFile(
        handle,
        "w",
        pyzipper.ZIP_STORED,
        encryption=pyzipper.WZ_AES,
        encryption_kwargs={"nbits": 256, "force_wz_aes_version": _AE_2},
    ) as archive:
        archive.setpassword(key.password)
        files.append(
            _add_file(archive, DATABASE_NAME, snapshot, created_at)
        )
        for row in attachments:
            source = root / row.path.removeprefix(ATTACHMENT_PREFIX)
            try:
                added = _add_file(archive, row.path, source, created_at)
            except FileNotFoundError:
                if row.required:
                    raise _AttachmentVanished(row.id) from None
                continue
            if row.required and (
                added.size != row.size or added.sha256 != row.sha256
            ):
                raise BackupError(
                    f"Soubor přílohy č. {row.id} je na disku poškozený.",
                    "attachment_damaged",
                )
            files.append(added)
        applied: dict[str, list[str]] = {}
        for app, name in sorted(migrations):
            applied.setdefault(app, []).append(name)
        manifest = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "created_at": created_at.isoformat(),
            "app_commit": settings.APP_COMMIT,
            "migrations": applied,
            "files": [
                {"path": item.path, "size": item.size, "sha256": item.sha256}
                for item in files
            ],
        }
        archive.writestr(
            _zip_info(MANIFEST_NAME, created_at),
            json.dumps(manifest, ensure_ascii=False, indent=1),
        )


def _zip_info(name: str, created_at: datetime) -> AESZipInfo:
    info = AESZipInfo(name, date_time=created_at.timetuple()[:6])
    info.external_attr = 0o600 << 16
    return info


def _add_file(
    archive: pyzipper.AESZipFile,
    name: str,
    source: Path,
    created_at: datetime,
) -> ArchiveFile:
    with (
        open(source, "rb") as reader,
        archive.open(
            _zip_info(name, created_at), "w", force_zip64=True
        ) as writer,
    ):
        size, sha256 = copy_and_hash(reader, writer)
    return ArchiveFile(path=name, size=size, sha256=sha256)


def copy_and_hash(
    reader: Any, writer: Any | None, limit: int | None = None
) -> tuple[int, str]:
    """Kopíruj po částech; s ``limit`` skonči hned po jeho překročení."""

    digest = hashlib.sha256()
    size = 0
    while chunk := reader.read(CHUNK_SIZE):
        size += len(chunk)
        if limit is not None and size > limit:
            break
        digest.update(chunk)
        if writer is not None:
            writer.write(chunk)
    return size, digest.hexdigest()


# --- ověření -------------------------------------------------------------


def damaged_error() -> BackupError:
    return BackupError(
        "Záloha je poškozená nebo to není záloha Stemmy.", "backup_damaged"
    )


def verify_backup(
    path: Path, *, work: Path, key: BackupKey | None = None
) -> VerifiedBackup:
    """Přečti celou zálohu z cíle a ověř obsah i shodu s databází.

    Bez ``key`` se použije klíč uložený na serveru.
    """

    key = key or load_key()
    with translated_errors():
        if not path.is_file():
            raise BackupError("Soubor zálohy neexistuje.", "backup_missing")
        make_private_dir(work)
        with open(path, "rb") as handle:
            _forget_cached_pages(handle)
            size, sha256 = copy_and_hash(handle, None)
            handle.seek(0)
            with readable_archive(handle, size, key) as archive:
                manifest = _read_manifest(archive)
                _verify_content(archive, manifest, work)
    return VerifiedBackup(
        path=path, size=size, sha256=sha256, manifest=manifest
    )


def _forget_cached_pages(handle: BinaryIO) -> None:
    """Na Linuxu čti z disku nebo NASu, ne ze stránek v paměti."""

    if hasattr(os, "posix_fadvise"):
        os.posix_fadvise(handle.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


@contextmanager
def readable_archive(
    handle: BinaryIO, size: int, key: BackupKey
) -> Iterator[pyzipper.AESZipFile]:
    """Otevři nedůvěryhodný archiv a pusť dál jen očekávanou strukturu."""

    try:
        with pyzipper.AESZipFile(handle) as archive:
            entries = archive.infolist()
            if any(not info.is_encrypted for info in entries):
                raise BackupError(
                    "Záloha není šifrovaná, takovou Stemma nepřijímá.",
                    "backup_not_encrypted",
                )
            names = {info.filename for info in entries}
            if (
                len(names) != len(entries)
                or not {MANIFEST_NAME, DATABASE_NAME} <= names
                or not all(_is_expected_entry(info) for info in entries)
                # Bez komprese se obsah nemůže vejít do menšího souboru;
                # odmítne to i položky, které se v archivu překrývají.
                or sum(info.compress_size for info in entries) > size
            ):
                raise damaged_error()
            archive.setpassword(key.password)
            _check_key(archive)
            yield archive
    except (
        pyzipper.BadZipFile,
        pyzipper.LargeZipFile,
        struct.error,
        NotImplementedError,
        RuntimeError,
        EOFError,
        ValueError,
    ):
        raise damaged_error() from None


def _check_key(archive: pyzipper.AESZipFile) -> None:
    """Rozliš cizí klíč od poškozeného souboru.

    Každá položka nese dva bajty k ověření hesla. Nesouhlasí-li u soupisu ani
    u databáze, jde o jiný klíč; jediný neúspěch znamená poškození.
    """

    refused = 0
    for name in (MANIFEST_NAME, DATABASE_NAME):
        try:
            archive.open(name).close()
        except RuntimeError:
            refused += 1
    if refused == 2:
        raise BackupError(
            "Šifrovací klíč k této záloze nepatří.", "wrong_key"
        )
    if refused:
        raise damaged_error()


def _is_expected_entry(info: AESZipInfo) -> bool:
    if (
        info.compress_type != pyzipper.ZIP_STORED
        # Jiné druhy ZIP šifrování a záplat Stemma nikdy nezapisuje.
        or info.flag_bits & 0x60
        or info.wz_aes_vendor_id != b"AE"
        or info.wz_aes_version != _AE_2
        or info.wz_aes_strength != _AES_256
        or info.compress_size != info.file_size + _AES_OVERHEAD
        or info.orig_filename != info.filename
    ):
        return False
    return info.filename == MANIFEST_NAME or _is_content_name(info.filename)


def _is_content_name(name: str) -> bool:
    if name == DATABASE_NAME:
        return True
    match = _BLOB_PATTERN.fullmatch(name)
    return match is not None and match[2].startswith(match[1])


def _read_manifest(archive: pyzipper.AESZipFile) -> Manifest:
    if archive.getinfo(MANIFEST_NAME).file_size > _MAXIMUM_MANIFEST_SIZE:
        raise damaged_error()
    try:
        data = json.loads(archive.read(MANIFEST_NAME))
        if data["format"] != FORMAT_NAME:
            raise damaged_error()
        version = data["format_version"]
        if type(version) is not int or version < FORMAT_VERSION:
            raise damaged_error()
        if version > FORMAT_VERSION:
            raise newer_version_error()
        files = {}
        for item in data["files"]:
            entry = ArchiveFile(item["path"], item["size"], item["sha256"])
            if (
                not _is_content_name(entry.path)
                or entry.path in files
                or type(entry.size) is not int
                or entry.size != archive.getinfo(entry.path).file_size
                or not _SHA256_PATTERN.fullmatch(entry.sha256)
            ):
                raise damaged_error()
            files[entry.path] = entry
        migrations = frozenset(
            (app, name)
            for app, names in data["migrations"].items()
            for name in names
        )
        created_at = datetime.fromisoformat(data["created_at"])
        app_commit = data["app_commit"]
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError):
        raise damaged_error() from None
    if (
        created_at.tzinfo is None
        or not isinstance(app_commit, str)
        or {MANIFEST_NAME, *files} != set(archive.namelist())
    ):
        raise damaged_error()
    return Manifest(
        created_at=created_at,
        app_commit=app_commit,
        migrations=migrations,
        files=files,
    )


def newer_version_error() -> BackupError:
    return BackupError(
        "Záloha pochází z novější verze Stemmy. Nejdřív aktualizujte "
        "aplikaci.",
        "backup_newer",
    )


def extract_entry(
    archive: pyzipper.AESZipFile,
    entry: ArchiveFile,
    writer: BinaryIO | None,
) -> None:
    """Přečti jednu položku a porovnej ji se soupisem."""

    with archive.open(entry.path) as reader:
        size, sha256 = copy_and_hash(reader, writer, limit=entry.size)
    if size != entry.size or sha256 != entry.sha256:
        raise damaged_error()


def _verify_content(
    archive: pyzipper.AESZipFile, manifest: Manifest, work: Path
) -> None:
    require_space(work, manifest.files[DATABASE_NAME].size)
    with tempfile.TemporaryDirectory(
        prefix=_TEMPORARY_PREFIX, dir=work
    ) as folder:
        database = Path(folder) / DATABASE_NAME
        for entry in manifest.files.values():
            if entry.path == DATABASE_NAME:
                with create_private_file(database) as writer:
                    extract_entry(archive, entry, writer)
            else:
                extract_entry(archive, entry, None)
        verify_database(database, manifest)


def verify_database(path: Path, manifest: Manifest) -> None:
    """Zkontroluj databázi a to, že k ní patří právě přiložené soubory."""

    try:
        with closing(_open_database(path)) as database:
            if database.execute("PRAGMA integrity_check").fetchall() != [
                ("ok",)
            ] or database.execute("PRAGMA foreign_key_check").fetchone():
                raise BackupError(
                    "Databáze v záloze neprošla kontrolou.",
                    "database_damaged",
                )
            attachments = _read_attachments(database)
            migrations = _read_migrations(database)
    except sqlite3.Error:
        raise BackupError(
            "Databáze v záloze neprošla kontrolou.", "database_damaged"
        ) from None
    known = {row.path for row in attachments}
    included = manifest.files.keys() - {DATABASE_NAME}
    if migrations != manifest.migrations or included - known:
        raise damaged_error()
    for row in attachments:
        entry = manifest.files.get(row.path)
        if row.required and (
            entry is None
            or entry.size != row.size
            or entry.sha256 != row.sha256
        ):
            raise BackupError(
                f"V záloze chybí nebo nesouhlasí příloha č. {row.id}.",
                "attachment_mismatch",
            )


