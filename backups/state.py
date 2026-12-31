"""Stav záloh v souboru datové složky.

Úvodní stránka čte jen tento soubor, takže ji nedostupný NAS nezpomalí.
Chybějící nebo poškozený soubor znamená „nic nevíme“, nikdy chybu stránky.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.files import locks
from django.utils import timezone

from .archive import BACKUP_NAME_PATTERN, VerifiedBackup, remove_quietly
from .common import (
    BackupError,
    create_private_file,
    flush_to_disk,
    make_private_dir,
    sync_directory,
)

STATE_NAME = "stav-zaloh.json"
OVERDUE_AFTER = timedelta(days=14)
_VERSION = 1
_MAXIMUM_SIZE = 4 * 1024 * 1024
_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class BackupRecord:
    name: str
    size: int
    sha256: str
    at: datetime


@dataclass(frozen=True, slots=True)
class BackupFailure:
    message: str
    at: datetime


@dataclass(frozen=True, slots=True)
class BackupState:
    """``verified`` jsou ověřené zálohy na NASu, čas je čas vytvoření."""

    verified: dict[str, BackupRecord] = field(default_factory=dict)
    download: BackupRecord | None = None
    failure: BackupFailure | None = None
    is_damaged: bool = False

    @property
    def latest(self) -> BackupRecord | None:
        return max(
            self.verified.values(), key=lambda record: record.at, default=None
        )


@dataclass(frozen=True, slots=True)
class BackupReminder:
    """Údaje pro superusera na úvodní stránce."""

    nas: BackupRecord | None
    nas_days: int | None
    download: BackupRecord | None
    is_overdue: bool


def read_state(work: Path | None = None) -> BackupState:
    path = Path(work or settings.BACKUP_WORK_DIR) / STATE_NAME
    try:
        if path.stat().st_size > _MAXIMUM_SIZE:
            raise ValueError
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != _VERSION:
            raise ValueError
        records = [_read_record(item) for item in data["verified"]]
        return BackupState(
            verified={record.name: record for record in records},
            download=_optional(data["download"], _read_record),
            failure=_optional(data["failure"], _read_failure),
        )
    except FileNotFoundError:
        return BackupState()
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        RecursionError,
    ):
        return BackupState(is_damaged=True)


def get_reminder(now: datetime | None = None) -> BackupReminder:
    state = read_state()
    age = (now or timezone.now()) - state.latest.at if state.latest else None
    return BackupReminder(
        nas=state.latest,
        nas_days=max(age.days, 0) if age is not None else None,
        download=state.download,
        is_overdue=age is None or age > OVERDUE_AFTER,
    )


def record_nas_backup(backup: VerifiedBackup, *, is_new: bool = True) -> None:
    """Zapiš ověřenou zálohu na NASu; nová zruší záznam o neúspěchu."""

    record = _from_backup(backup, backup.manifest.created_at)
    _update(
        lambda state: replace(
            state,
            verified={**state.verified, record.name: record},
            failure=None if is_new else state.failure,
        )
    )


def record_download(backup: VerifiedBackup) -> None:
    """Zapiš odeslání celého souboru; doručení server ověřit neumí."""

    record = _from_backup(backup, timezone.now())
    _update(lambda state: replace(state, download=record))


def record_failure(error: BackupError) -> None:
    failure = BackupFailure(message=str(error), at=timezone.now())
    _update(lambda state: replace(state, failure=failure))


def forget_backups(names: Iterable[str]) -> None:
    """Zapomeň zálohy, které majitel z NASu smazal."""

    gone = set(names)
    _update(
        lambda state: replace(
            state,
            verified={
                name: record
                for name, record in state.verified.items()
                if name not in gone
            },
        )
    )


def is_configured_target(folder: Path) -> bool:
    """Místní záloha se nesmí tvářit jako záloha na NASu."""

    target = settings.BACKUP_TARGET_DIR
    return target is not None and os.path.abspath(folder) == os.path.abspath(
        target
    )


def _update(change: Callable[[BackupState], BackupState]) -> None:
    work = Path(settings.BACKUP_WORK_DIR)
    make_private_dir(work)
    with open(work / "stav.lock", "a+b") as handle:
        locks.lock(handle, locks.LOCK_EX)
        state = change(read_state(work))
        temporary = work / f"{STATE_NAME}.cast"
        remove_quietly(temporary)
        content = {
            "version": _VERSION,
            "verified": [
                _write_record(record) for record in state.verified.values()
            ],
            "download": _optional(state.download, _write_record),
            "failure": _optional(
                state.failure,
                lambda item: {
                    "message": item.message,
                    "at": item.at.isoformat(),
                },
            ),
        }
        with create_private_file(temporary) as writer:
            writer.write(
                json.dumps(content, ensure_ascii=False, indent=1).encode()
            )
            flush_to_disk(writer)
        os.replace(temporary, work / STATE_NAME)
        sync_directory(work)


def _optional(value: Any, convert: Callable[[Any], Any]) -> Any:
    return None if value is None else convert(value)


def _from_backup(backup: VerifiedBackup, at: datetime) -> BackupRecord:
    return BackupRecord(
        name=backup.name, size=backup.size, sha256=backup.sha256, at=at
    )


def _write_record(record: BackupRecord) -> dict[str, Any]:
    return {
        "name": record.name,
        "size": record.size,
        "sha256": record.sha256,
        "at": record.at.isoformat(),
    }


def _read_time(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError
    return result


def _read_record(data: dict[str, Any]) -> BackupRecord:
    record = BackupRecord(
        name=data["name"],
        size=data["size"],
        sha256=data["sha256"],
        at=_read_time(data["at"]),
    )
    if (
        not BACKUP_NAME_PATTERN.fullmatch(record.name)
        or type(record.size) is not int
        or record.size < 0
        or not _SHA256_PATTERN.fullmatch(record.sha256)
    ):
        raise ValueError
    return record


def _read_failure(data: dict[str, Any]) -> BackupFailure:
    if not isinstance(data["message"], str):
        raise ValueError
    return BackupFailure(message=data["message"], at=_read_time(data["at"]))
