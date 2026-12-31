from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from backups.common import BackupError
from backups.restore import restore_backup


class Command(BaseCommand):
    help = "Obnoví databázi a přílohy ze zálohy. Aplikace musí být zastavená."

    def add_arguments(self, parser) -> None:
        parser.add_argument("backup", type=Path)
        parser.add_argument(
            "--replace-existing",
            action="store_true",
            help="Nahradí existující data; původní přesune stranou.",
        )

    def handle(self, *args, **options) -> None:
        try:
            result = restore_backup(
                options["backup"],
                replace_existing=options["replace_existing"],
            )
        except BackupError as error:
            raise CommandError(str(error)) from None
        manifest = result.backup.manifest
        self.stdout.write(
            self.style.SUCCESS(
                f"Obnoveno ze zálohy z {manifest.created_at.isoformat()}, "
                f"počet příloh: {manifest.attachment_count}."
            )
        )
        if result.previous is not None:
            self.stdout.write(
                f"Původní data jsou ve složce {result.previous}."
            )
        self.stdout.write(
            "Teď spusťte migrate a potom aplikaci. Uživatelé se přihlásí "
            "znovu."
        )
