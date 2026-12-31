from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from backups.common import BackupError
from backups.targets import prepare_target


class Command(BaseCommand):
    help = "Jednou označí existující složku jako cíl záloh."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "target",
            type=Path,
            nargs="?",
            default=settings.BACKUP_TARGET_DIR,
            help="Cílová složka; výchozí je STEMMA_BACKUP_DIR.",
        )
        parser.add_argument(
            "--local-disk",
            action="store_true",
            help="Dovolí složku na stejném disku, jako jsou data.",
        )

    def handle(self, *args, **options) -> None:
        if options["target"] is None:
            raise CommandError("Zadejte cílovou složku.")
        try:
            marker = prepare_target(
                options["target"], local_disk=options["local_disk"]
            )
        except BackupError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(
            self.style.SUCCESS(f"Složka je připravená: {marker.parent}")
        )
