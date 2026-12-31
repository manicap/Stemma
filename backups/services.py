"""Zálohy tak, jak je používá stránka i příkazová řádka, včetně stavu."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from django.conf import settings
from django.utils import timezone

from .archive import (
    BACKUP_NAME_PATTERN,
    VerifiedBackup,
    create_backup,
    create_download,
    remove_quietly,
    translated_errors,
)
from .common import CHUNK_SIZE, BackupError, check_target
from .state import (
    BackupState,
    forget_backups,
    is_configured_target,
    read_state,
    record_download,
    record_failure,
    record_nas_backup,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class StoredBackup:
    name: str
    created_at: datetime
    size: int
    is_verified: bool


@dataclass(frozen=True, slots=True)
class TargetOverview:
    backups: tuple[StoredBackup, ...]
    total_size: int
    free_space: int


def save_state(action: Callable[[], None]) -> bool:
    """Hotová záloha platí, i když se o ní nepodaří zapsat stav."""

    try:
        action()
    except OSError:
        logger.warning("Stav záloh se nepodařilo zapsat.")
        return False
    return True


def back_up(target: Path | None) -> VerifiedBackup:
    """Vytvoř zálohu; do stavu se píše jen záloha na nastavený NAS."""

    recorded = target is None or is_configured_target(target)
    try:
        backup = create_backup(target=target)
    except BackupError as error:
        # Souběh není neúspěch, výsledek zapíše běžící záloha.
        if recorded and error.code != "already_running":
            save_state(lambda: record_failure(error))
        raise
    if recorded:
        save_state(lambda: record_nas_backup(backup))
    return backup


def read_target(state: BackupState) -> TargetOverview:
    """Přečti přehled záloh na NASu a srovnej s ním zapsaný stav."""

    target = check_target(settings.BACKUP_TARGET_DIR)
    backups = []
    with translated_errors():
        for path in target.iterdir():
            match = BACKUP_NAME_PATTERN.fullmatch(path.name)
            if match is None or not path.is_file():
                continue
            try:
                created_at = datetime.strptime(match[1], "%Y-%m-%d_%H%M%S")
            except ValueError:
                continue
            size = path.stat().st_size
            record = state.verified.get(path.name)
            backups.append(
                StoredBackup(
                    name=path.name,
                    created_at=timezone.make_aware(created_at),
                    size=size,
                    is_verified=record is not None and record.size == size,
                )
            )
        free_space = shutil.disk_usage(target).free
    # Stav se četl před složkou, novější záloha se tedy zapomenout nemůže.
    gone = state.verified.keys() - {backup.name for backup in backups}
    if gone:
        save_state(lambda: forget_backups(gone))
    backups.sort(key=lambda backup: backup.name, reverse=True)
    return TargetOverview(
        backups=tuple(backups),
        total_size=sum(backup.size for backup in backups),
        free_space=free_space,
    )


class DownloadStream:
    """Odesílá dočasnou zálohu po částech a vždy po sobě uklidí."""

    def __init__(self, backup: VerifiedBackup, handle: BinaryIO) -> None:
        self.backup = backup
        self._handle = handle
        if os.name != "nt":
            # Linux dovolí číst i smazaný soubor, takže nezbude ani po pádu.
            remove_quietly(backup.path)

    def __iter__(self) -> DownloadStream:
        return self

    def __next__(self) -> bytes:
        try:
            chunk = b"" if self._handle.closed else self._handle.read(CHUNK_SIZE)
        except OSError:
            # Text chyby by do logu serveru zapsal cestu k souboru.
            logger.warning("Čtení připravené zálohy selhalo.")
            raise RuntimeError("Odesílání zálohy selhalo.") from None
        if chunk:
            return chunk
        if not self._handle.closed:
            self.close()
            save_state(lambda: record_download(self.backup))
        raise StopIteration

    def close(self) -> None:
        with suppress(OSError):
            self._handle.close()
        remove_quietly(self.backup.path)


def open_download() -> DownloadStream:
    backup, handle = create_download()
    return DownloadStream(backup, handle)
