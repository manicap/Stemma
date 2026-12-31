"""Společný základ záloh: chyby, cesty, zámky a drobné souborové operace."""

from __future__ import annotations

import errno
import os
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from django.conf import settings
from django.core.files import locks

MARKER_NAME = ".stemma-zalohy"
CHUNK_SIZE = 1024 * 1024
SPACE_RESERVE = 32 * 1024 * 1024
_LOCK_ATTEMPTS = 5
SQLITE_SIDECARS = ("-wal", "-shm", "-journal")
_LOW_SPACE_ERRNOS = {errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)}


class BackupError(Exception):
    """Srozumitelná chyba pro uživatele.

    Text nikdy neobsahuje název přílohy ani interní klíč souboru; příloha se
    označuje jen svým číslem.
    """

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class DataPaths:
    """Místa, se kterými zálohy pracují."""

    database: Path
    attachments: Path
    work: Path

    @classmethod
    def from_settings(cls) -> DataPaths:
        return cls(
            database=Path(settings.DATABASES["default"]["NAME"]),
            attachments=Path(settings.PROTECTED_ATTACHMENTS_ROOT),
            work=Path(settings.BACKUP_WORK_DIR),
        )


def storage_error(error: OSError) -> BackupError:
    """Převeď chybu disku na hlášku; původní text by prozradil cesty."""

    if error.errno in _LOW_SPACE_ERRNOS:
        return low_space_error()
    return BackupError(
        "Čtení nebo zápis souborů selhal. Zkontrolujte, že je NAS připojený "
        "a že má Stemma ke složkám práva.",
        "storage_failed",
    )


def low_space_error() -> BackupError:
    return BackupError("Na disku není dost volného místa.", "low_space")


def require_space(folder: Path, needed: int) -> None:
    if shutil.disk_usage(folder).free < needed + SPACE_RESERVE:
        raise low_space_error()


def same_device(first: Path, second: Path) -> bool:
    return first.stat().st_dev == second.stat().st_dev


def make_private_dir(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)


def create_private_file(path: Path) -> BinaryIO:
    """Založ nový soubor čitelný jen vlastníkem; existující nepřepiš."""

    return open(
        path,
        "xb",
        opener=lambda name, flags: os.open(name, flags, 0o600),
    )


def flush_to_disk(handle: BinaryIO) -> None:
    handle.flush()
    os.fsync(handle.fileno())


def sync_directory(path: Path) -> None:
    """Potvrď přejmenování na disk; Windows a některé NASy to neumí."""

    if os.name == "nt":
        return
    try:
        descriptor = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def check_target(target: Path | None) -> Path:
    """Ověř cílovou složku; bez značky by šlo o odpojený NAS."""

    if target is None:
        raise BackupError(
            "Cílová složka záloh není nastavená (STEMMA_BACKUP_DIR).",
            "target_not_configured",
        )
    try:
        if not target.is_dir():
            raise BackupError(
                "Cílová složka záloh není dostupná. NAS nejspíš není "
                "připojený.",
                "target_unavailable",
            )
        if not (target / MARKER_NAME).is_file():
            raise BackupError(
                f"V cílové složce chybí značka {MARKER_NAME}. NAS nejspíš "
                "není připojený. Novou složku nejdřív připravte příkazem "
                "prepare_backup_target.",
                "marker_missing",
            )
    except OSError as error:
        raise storage_error(error) from None
    return target


def _open_lock(work: Path, name: str) -> BinaryIO:
    make_private_dir(work)
    return open(work / name, "a+b")


@contextmanager
def backup_lock(work: Path) -> Iterator[None]:
    """Nepusť dvě zálohy zároveň.

    Zámek drží operační systém, takže po pádu procesu sám zmizí; zbylý soubor
    nic neblokuje.
    """

    with _open_lock(work, "zaloha.lock") as handle:
        for _ in range(_LOCK_ATTEMPTS):
            if locks.lock(handle, locks.LOCK_EX | locks.LOCK_NB):
                break
            # Stránka Zálohy zámek na okamžik zkouší, to není běžící záloha.
            time.sleep(0.1)
        else:
            raise BackupError(
                "Jiná záloha nebo obnova právě běží.", "already_running"
            )
        yield


def backup_is_running(work: Path) -> bool:
    try:
        with _open_lock(work, "zaloha.lock") as handle:
            return not locks.lock(handle, locks.LOCK_EX | locks.LOCK_NB)
    except OSError:
        return False


def hold_application_lock(work: Path) -> BinaryIO:
    """Označ běžící aplikaci; vrácený soubor musí zůstat otevřený."""

    handle = _open_lock(work, "aplikace.lock")
    if not locks.lock(handle, locks.LOCK_SH | locks.LOCK_NB):
        handle.close()
        raise BackupError(
            "Právě probíhá obnova ze zálohy, aplikaci teď nelze spustit.",
            "restore_running",
        )
    return handle


@contextmanager
def stopped_application(work: Path) -> Iterator[None]:
    """Pusť obnovu jen při zastavené aplikaci."""

    with _open_lock(work, "aplikace.lock") as handle:
        if not locks.lock(handle, locks.LOCK_EX | locks.LOCK_NB):
            raise BackupError(
                "Aplikace ještě běží. Před obnovou ji zastavte.",
                "application_running",
            )
        yield
