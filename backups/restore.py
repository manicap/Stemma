"""Obnova databáze a příloh ze zálohy při zastavené aplikaci.

Nová data se nejdřív celá připraví vedle ostrých. Teprve potom se původní
soubory přesunou stranou a nové na jejich místo. Přesuny se zapisují, takže
selhání kteréhokoli z nich vrátí předchozí stav.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

from .archive import (
    ATTACHMENT_PREFIX,
    DATABASE_NAME,
    Manifest,
    VerifiedBackup,
    damaged_error,
    extract_entry,
    newer_version_error,
    readable_archive,
    remove_quietly,
    translated_errors,
    verify_backup,
    verify_database,
)
from .common import (
    SQLITE_SIDECARS,
    BackupError,
    DataPaths,
    backup_lock,
    create_private_file,
    flush_to_disk,
    make_private_dir,
    require_space,
    stopped_application,
    sync_directory,
)
from .keys import BackupKey, load_key


@dataclass(frozen=True, slots=True)
class RestoreResult:
    backup: VerifiedBackup
    previous: Path | None


def restore_backup(
    source: Path,
    *,
    replace_existing: bool = False,
    paths: DataPaths | None = None,
    key: BackupKey | None = None,
) -> RestoreResult:
    """Ověř zálohu a nahraď jí data; původní data zůstanou stranou.

    Bez ``key`` se použije klíč uložený na serveru.
    """

    key = key or load_key()
    paths = paths or DataPaths.from_settings()
    with (
        translated_errors(),
        stopped_application(paths.work),
        backup_lock(paths.work),
    ):
        occupied = _has_data(paths)
        if occupied and not replace_existing:
            raise BackupError(
                "V cílovém umístění už data jsou. K jejich nahrazení je "
                "potřeba přepínač --replace-existing; původní data se jen "
                "přesunou stranou.",
                "target_not_empty",
            )
        backup = verify_backup(source, work=paths.work, key=key)
        _check_version(backup.manifest)
        stamp = f"{timezone.localtime():%Y-%m-%d_%H%M%S}"
        database_stage = paths.database.with_name(
            f".obnova-{stamp}-{paths.database.name}"
        )
        attachments_stage = paths.attachments.with_name(
            f".obnova-{stamp}-{paths.attachments.name}"
        )
        try:
            _prepare(
                backup, paths, database_stage, attachments_stage, key
            )
            previous = _swap(
                paths, database_stage, attachments_stage, stamp
            )
        finally:
            # Po úspěšné výměně už na těchto místech nic není.
            for suffix in ("", *SQLITE_SIDECARS):
                remove_quietly(Path(f"{database_stage}{suffix}"))
            shutil.rmtree(attachments_stage, ignore_errors=True)
    return RestoreResult(
        backup=backup, previous=previous if occupied else None
    )


def _database_files(database: Path) -> list[Path]:
    return [Path(f"{database}{suffix}") for suffix in ("", *SQLITE_SIDECARS)]


def _has_data(paths: DataPaths) -> bool:
    if any(
        path.exists() and path.stat().st_size
        for path in _database_files(paths.database)
    ):
        return True
    return paths.attachments.exists() and (
        not paths.attachments.is_dir()
        or any(paths.attachments.iterdir())
    )


def _check_version(manifest: Manifest) -> None:
    """Odmítni zálohu s migrací, kterou běžící aplikace nezná."""

    loader = MigrationLoader(None, ignore_no_migrations=True)
    known = set(loader.disk_migrations)
    for migration in loader.disk_migrations.values():
        known.update(migration.replaces)
    if manifest.migrations - known:
        raise newer_version_error()


def _prepare(
    backup: VerifiedBackup,
    paths: DataPaths,
    database_stage: Path,
    attachments_stage: Path,
    key: BackupKey,
) -> None:
    """Rozbal vše vedle ostrých dat a každý soubor znovu porovnej."""

    manifest = backup.manifest
    for folder in {paths.database.parent, paths.attachments.parent}:
        make_private_dir(folder)
        require_space(folder, manifest.total_size)
    make_private_dir(attachments_stage)
    with (
        open(backup.path, "rb") as handle,
        readable_archive(handle, backup.size, key) as archive,
    ):
        for entry in manifest.files.values():
            if entry.path == DATABASE_NAME:
                destination = database_stage
            else:
                destination = attachments_stage.joinpath(
                    *entry.path.removeprefix(ATTACHMENT_PREFIX).split("/")
                )
                _make_private_parents(destination.parent, attachments_stage)
            if entry.path not in archive.namelist():
                raise damaged_error()
            with create_private_file(destination) as writer:
                extract_entry(archive, entry, writer)
                flush_to_disk(writer)
    verify_database(database_stage, manifest)
    _forget_sessions(database_stage)


def _make_private_parents(folder: Path, root: Path) -> None:
    """``mkdir(parents=True)`` by mezilehlým složkám nedal daná práva."""

    if folder == root or folder.is_dir():
        return
    _make_private_parents(folder.parent, root)
    folder.mkdir(mode=0o700)


def _forget_sessions(database: Path) -> None:
    """Přihlášení z doby zálohy se neobnoví, uživatelé se přihlásí znovu."""

    with closing(sqlite3.connect(database)) as connection:
        with connection:
            connection.execute("DELETE FROM django_session")


def _swap(
    paths: DataPaths,
    database_stage: Path,
    attachments_stage: Path,
    stamp: str,
) -> Path:
    """Vyměň data přejmenováním; při chybě vrať všechny provedené kroky."""

    aside = paths.database.parent / f"puvodni-{stamp}"
    # Přílohy mohou ležet na jiném disku, stranou proto jdou vedle sebe.
    attachments_aside = (
        paths.attachments.parent / f"puvodni-{stamp}" / paths.attachments.name
    )
    moves: list[tuple[Path, Path]] = []

    def move(origin: Path, destination: Path) -> None:
        if destination.exists():
            raise BackupError(
                "Cíl přesunu už existuje, obnova byla zrušena.",
                "restore_conflict",
            )
        os.rename(origin, destination)
        moves.append((origin, destination))

    make_private_dir(aside)
    make_private_dir(attachments_aside.parent)
    try:
        # Soubory -wal a -shm patří k původní databázi. U nové by ji poškodily.
        for path in _database_files(paths.database):
            if path.exists():
                move(path, aside / path.name)
        if paths.attachments.exists():
            move(paths.attachments, attachments_aside)
        move(attachments_stage, paths.attachments)
        move(database_stage, paths.database)
    except BaseException:
        _undo(moves, aside)
        for folder in {aside, attachments_aside.parent}:
            _remove_empty(folder)
        raise
    for folder in {
        aside,
        attachments_aside.parent,
        paths.database.parent,
        paths.attachments.parent,
    }:
        sync_directory(folder)
        if folder in (aside, attachments_aside.parent):
            _remove_empty(folder)
    return aside


def _undo(moves: list[tuple[Path, Path]], aside: Path) -> None:
    try:
        for origin, destination in reversed(moves):
            os.rename(destination, origin)
    except OSError:
        raise BackupError(
            "Obnova selhala a původní data se nepodařilo vrátit na místo. "
            f"Nic nebylo smazáno, původní data jsou ve složce {aside}. "
            "Aplikaci nespouštějte a vraťte je ručně.",
            "rollback_failed",
        ) from None


def _remove_empty(folder: Path) -> None:
    try:
        folder.rmdir()
    except OSError:
        pass
