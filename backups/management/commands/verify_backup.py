from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from backups.archive import verify_backup
from backups.common import BackupError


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
        manifest = backup.manifest
        self.stdout.write(self.style.SUCCESS("Záloha je v pořádku."))
        self.stdout.write(f"Vytvořena: {manifest.created_at.isoformat()}")
        self.stdout.write(f"Commit aplikace: {manifest.app_commit or '–'}")
        self.stdout.write(f"Počet příloh: {manifest.attachment_count}")
        self.stdout.write(f"SHA-256: {backup.sha256}")
