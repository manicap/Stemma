from django.core.management.base import BaseCommand, CommandError

from backups.common import BackupError
from backups.keys import ask_key, load_key


class Command(BaseCommand):
    help = "Porovná opsaný šifrovací klíč s uloženým."

    def handle(self, *args, **options) -> None:
        try:
            stored = load_key()
            matches = ask_key() == stored
        except BackupError as error:
            raise CommandError(str(error)) from None
        if not matches:
            raise CommandError(
                "Klíč nesouhlasí s uloženým. Opravte opis a zkuste to znovu."
            )
        self.stdout.write(self.style.SUCCESS("Opsaný klíč souhlasí."))
