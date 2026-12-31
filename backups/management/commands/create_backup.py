from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from backups.archive import create_backup
from backups.common import BackupError


class Command(BaseCommand):
    help = "Vytvoří a ověří zálohu databáze a příloh ve složce se značkou."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--target",
            type=Path,
            default=settings.BACKUP_TARGET_DIR,
            help="Cílová složka; výchozí je STEMMA_BACKUP_DIR.",
        )

    def handle(self, *args, **options) -> None:
        try:
            backup = create_backup(target=options["target"])
        except BackupError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(
            self.style.SUCCESS(f"Záloha je hotová a ověřená: {backup.path}")
        )
        self.stdout.write(f"Počet příloh: {backup.manifest.attachment_count}")
        self.stdout.write(f"Velikost: {backup.size} B")
        self.stdout.write(f"SHA-256: {backup.sha256}")
