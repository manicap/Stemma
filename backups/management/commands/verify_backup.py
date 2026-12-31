from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from backups.archive import BACKUP_NAME_PATTERN, verify_backup
from backups.common import BackupError
from backups.services import save_state
from backups.state import is_configured_target, record_nas_backup


class Command(BaseCommand):
    help = "Přečte celou zálohu a ověří otisky, databázi a přílohy."

    def add_arguments(self, parser) -> None:
        parser.add_argument("backup", type=Path)

    def handle(self, *args, **options) -> None:
        try:
            backup = verify_backup(
                options["backup"], work=Path(settings.BACKUP_WORK_DIR)
            )
        except BackupError as error:
            raise CommandError(str(error)) from None
        if is_configured_target(
            backup.path.parent
        ) and BACKUP_NAME_PATTERN.fullmatch(backup.name):
            save_state(lambda: record_nas_backup(backup, is_new=False))
        manifest = backup.manifest
        self.stdout.write(self.style.SUCCESS("Záloha je v pořádku."))
        self.stdout.write(f"Vytvořena: {manifest.created_at.isoformat()}")
        self.stdout.write(f"Commit aplikace: {manifest.app_commit or '–'}")
        self.stdout.write(f"Počet příloh: {manifest.attachment_count}")
        self.stdout.write(f"SHA-256: {backup.sha256}")
