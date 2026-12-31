"""Jednorázová příprava cílové složky záloh."""

from pathlib import Path

from .archive import translated_errors
from .common import MARKER_NAME, BackupError, DataPaths, same_device

_MARKER_TEXT = (
    "Tato složka je cílem záloh Stemmy. Bez tohoto souboru se do ní "
    "nezálohuje.\n"
)


def prepare_target(
    target: Path,
    *,
    local_disk: bool = False,
    paths: DataPaths | None = None,
) -> Path:
    """Vytvoř značku v existující složce, která neleží na disku s daty."""

    paths = paths or DataPaths.from_settings()
    with translated_errors():
        if not target.is_dir():
            raise BackupError(
                "Složka neexistuje. Připojte NAS a složku na něm založte.",
                "target_unavailable",
            )
        data = paths.database.parent
        if not local_disk and data.exists() and same_device(target, data):
            raise BackupError(
                "Složka leží na stejném disku jako data, NAS nejspíš není "
                "připojený. Jde-li o úmyslnou místní zálohu, použijte "
                "--local-disk.",
                "target_on_data_disk",
            )
        marker = target / MARKER_NAME
        if not marker.is_file():
            marker.write_text(_MARKER_TEXT, encoding="utf-8")
    return marker
