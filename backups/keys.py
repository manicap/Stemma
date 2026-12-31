"""Šifrovací klíč záloh.

Klíč má 256 náhodných bitů zapsaných tak, aby šel opsat z papíru. Zapsaný text
včetně pomlček je přímo heslem archivu, takže zálohu otevře i běžný program.
"""

from __future__ import annotations

import re
import secrets
from argparse import ArgumentParser
from dataclasses import dataclass, field
from getpass import getpass
from pathlib import Path
from typing import Any

from django.conf import settings

from .common import (
    BackupError,
    create_private_file,
    flush_to_disk,
    make_private_dir,
    storage_error,
    sync_directory,
)

# Bez písmen I, L, O a U: při opisování se pletou s číslicemi a s V.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_LOOKALIKES = str.maketrans("OIL", "011")
_BITS = 256
_LENGTH = 52
_GROUP = 4
_MAXIMUM_FILE_SIZE = 4096


@dataclass(frozen=True, slots=True)
class BackupKey:
    """``repr`` text klíče neukazuje, aby se nedostal do výpisu chyby."""

    text: str = field(repr=False)

    @property
    def password(self) -> bytes:
        return self.text.encode("ascii")


def _format_key(value: int) -> BackupKey:
    characters = "".join(
        _ALPHABET[(value >> (5 * position)) & 31]
        for position in reversed(range(_LENGTH))
    )
    return BackupKey(
        "-".join(
            characters[start : start + _GROUP]
            for start in range(0, _LENGTH, _GROUP)
        )
    )


def parse_key(text: str) -> BackupKey:
    """Přijmi opsaný klíč bez ohledu na velikost písmen, mezery a pomlčky."""

    characters = re.sub(r"[\s\-–—]", "", text).upper().translate(_LOOKALIKES)
    if len(characters) == _LENGTH and set(characters) <= set(_ALPHABET):
        value = 0
        for character in characters:
            value = value * 32 + _ALPHABET.index(character)
        if value < 2**_BITS:
            return _format_key(value)
    raise BackupError(
        f"Klíč není zapsaný správně. Má {_LENGTH // _GROUP} skupin po "
        f"{_GROUP} znacích.",
        "key_format",
    )


def _key_path() -> Path:
    return Path(settings.BACKUP_KEY_FILE)


def load_key() -> BackupKey:
    try:
        with open(_key_path(), "rb") as handle:
            content = handle.read(_MAXIMUM_FILE_SIZE)
    except FileNotFoundError:
        raise BackupError(
            "Chybí šifrovací klíč záloh, bez něj se nezálohuje. Nový vytvoří "
            "příkaz create_backup_key. Existující zálohu ověříte a obnovíte "
            "s opsaným klíčem přepínačem --ask-key.",
            "key_missing",
        ) from None
    except OSError:
        raise BackupError(
            "Soubor se šifrovacím klíčem nejde přečíst. Zkontrolujte jeho "
            "práva.",
            "key_unreadable",
        ) from None
    try:
        return parse_key(content.decode("ascii"))
    except (BackupError, UnicodeDecodeError):
        raise BackupError(
            "Soubor se šifrovacím klíčem je poškozený. Zapište do něj znovu "
            "opsaný klíč.",
            "key_invalid",
        ) from None


def create_key() -> BackupKey:
    """Vytvoř klíč jen tam, kde ještě žádný není."""

    path = _key_path()
    key = _format_key(secrets.randbits(_BITS))
    try:
        make_private_dir(path.parent)
        with create_private_file(path) as handle:
            try:
                handle.write(key.password + b"\n")
                flush_to_disk(handle)
            except BaseException:
                handle.close()
                path.unlink()
                raise
        sync_directory(path.parent)
    except FileExistsError:
        raise BackupError(
            "Šifrovací klíč už existuje a nepřepíše se. Starší zálohy by "
            "bez něj nešly otevřít.",
            "key_exists",
        ) from None
    except OSError as error:
        raise storage_error(error) from None
    return key


def ask_key() -> BackupKey:
    """Zeptej se na klíč tak, aby nebyl vidět na obrazovce ani v historii."""

    try:
        return parse_key(getpass("Opište šifrovací klíč (nezobrazuje se): "))
    except (EOFError, KeyboardInterrupt):
        raise BackupError("Klíč nebyl zadán.", "key_not_entered") from None


def add_key_argument(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--ask-key",
        action="store_true",
        help="Na šifrovací klíč se zeptá, místo aby použil uložený.",
    )


def requested_key(options: dict[str, Any]) -> BackupKey:
    if not options["ask_key"]:
        return load_key()
    # Dlouhý klíč se nemá opisovat zbytečně kvůli překlepu v cestě.
    if not options["backup"].is_file():
        raise BackupError("Soubor zálohy neexistuje.", "backup_missing")
    return ask_key()
