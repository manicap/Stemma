from django.core.management.base import BaseCommand, CommandError

from backups.common import BackupError
from backups.keys import create_key


class Command(BaseCommand):
    help = "Jednou vytvoří a vypíše šifrovací klíč záloh."

    def handle(self, *args, **options) -> None:
        try:
            key = create_key()
        except BackupError as error:
            raise CommandError(str(error)) from None
        self.stdout.write("Šifrovací klíč záloh:\n\n")
        self.stdout.write(f"    {key.text}\n\n")
        self.stdout.write(
            "Opište ho teď na papír nebo do správce hesel a uložte mimo "
            "Funbox i NAS.\n"
            "Znovu se nevypíše. Bez něj po ztrátě Funboxu žádnou zálohu "
            "neotevřete.\n"
            "Opis zkontrolujte příkazem check_backup_key."
        )
