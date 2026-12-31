"""Produkční nastavení načtené z proměnných prostředí.

Modul nic nečte sám: ``load_production_settings`` dostane prostředí jako
argument, takže ho lze ověřit bez spuštění celé aplikace.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from django.core.exceptions import ImproperlyConfigured

__all__ = ("is_production", "load_production_settings")

ENVIRONMENT_VARIABLE = "STEMMA_ENV"
_REQUIRED = ("STEMMA_SECRET_KEY", "STEMMA_ALLOWED_HOSTS", "STEMMA_DATA_DIR")
_MINIMUM_SECRET_KEY_LENGTH = 50
_LOCAL_HOSTS = ("localhost", "127.0.0.1")
SQLITE_LOCK_TIMEOUT_SECONDS = 20


def is_production(environ: Mapping[str, str]) -> bool:
    """Rozhodni režim; překlep v hodnotě nesmí tiše znamenat vývoj."""

    value = environ.get(ENVIRONMENT_VARIABLE, "").strip()
    if value == "production":
        return True
    if value in ("", "development"):
        return False
    raise ImproperlyConfigured(
        f"{ENVIRONMENT_VARIABLE} smí být jen production nebo development."
    )


def load_production_settings(
    environ: Mapping[str, str],
    *,
    base_dir: Path,
) -> dict[str, Any]:
    """Vrať hodnoty nastavení, nebo jmenuj všechny chybějící proměnné."""

    missing = [
        name for name in _REQUIRED if not environ.get(name, "").strip()
    ]
    if missing:
        raise ImproperlyConfigured(
            "Chybí povinné proměnné prostředí: " + ", ".join(missing) + "."
        )

    data_dir = _path(environ, "STEMMA_DATA_DIR")
    https = _flag(environ, "STEMMA_HTTPS")
    values: dict[str, Any] = {
        # DEBUG se v produkci záměrně z prostředí nečte.
        "DEBUG": False,
        "SECRET_KEY": _secret_key(environ),
        "ALLOWED_HOSTS": _allowed_hosts(environ),
        "DATABASES": {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": _path(
                    environ,
                    "STEMMA_DATABASE_PATH",
                    data_dir / "db.sqlite3",
                ),
                "OPTIONS": {
                    "timeout": SQLITE_LOCK_TIMEOUT_SECONDS,
                    "transaction_mode": "IMMEDIATE",
                    "init_command": "PRAGMA journal_mode=WAL;",
                },
            }
        },
        "PROTECTED_ATTACHMENTS_ROOT": _path(
            environ,
            "STEMMA_ATTACHMENTS_DIR",
            data_dir / "attachments",
        ),
        "STATIC_ROOT": _path(
            environ,
            "STEMMA_STATIC_ROOT",
            base_dir / "staticfiles",
        ),
        "BACKUP_WORK_DIR": _path(
            environ,
            "STEMMA_BACKUP_WORK_DIR",
            data_dir / "zalohy-pracovni",
        ),
        "BACKUP_TARGET_DIR": _path(environ, "STEMMA_BACKUP_DIR", None),
        "BACKUP_KEY_FILE": _path(
            environ,
            "STEMMA_BACKUP_KEY_FILE",
            data_dir / "zaloha.klic",
        ),
        "APP_COMMIT": environ.get("STEMMA_COMMIT", "").strip(),
        "SESSION_COOKIE_SECURE": https,
        "CSRF_COOKIE_SECURE": https,
        "SECURE_PROXY_SSL_HEADER": (
            ("HTTP_X_FORWARDED_PROTO", "https") if https else None
        ),
    }
    return values


def _path(
    environ: Mapping[str, str],
    name: str,
    default: Path | None = None,
) -> Path | None:
    value = environ.get(name, "").strip()
    if not value:
        return default
    path = Path(value)
    if not path.is_absolute():
        raise ImproperlyConfigured(f"{name} musí být absolutní cesta.")
    return path


def _flag(environ: Mapping[str, str], name: str) -> bool:
    value = environ.get(name, "").strip()
    if value in ("", "0"):
        return False
    if value == "1":
        return True
    raise ImproperlyConfigured(f"{name} smí být jen 0 nebo 1.")


def _secret_key(environ: Mapping[str, str]) -> str:
    value = environ["STEMMA_SECRET_KEY"].strip()
    if len(value) < _MINIMUM_SECRET_KEY_LENGTH:
        raise ImproperlyConfigured(
            "STEMMA_SECRET_KEY musí mít aspoň "
            f"{_MINIMUM_SECRET_KEY_LENGTH} náhodných znaků."
        )
    return value


def _allowed_hosts(environ: Mapping[str, str]) -> list[str]:
    hosts = [
        host.strip()
        for host in environ["STEMMA_ALLOWED_HOSTS"].split(",")
        if host.strip()
    ]
    if not hosts or "*" in hosts:
        raise ImproperlyConfigured(
            "STEMMA_ALLOWED_HOSTS musí vyjmenovat konkrétní adresy "
            "oddělené čárkou."
        )
    # Kontrola běhu se ptá zevnitř kontejneru.
    return list(dict.fromkeys((*hosts, *_LOCAL_HOSTS)))
