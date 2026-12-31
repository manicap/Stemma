from django.apps import AppConfig


class BackupsConfig(AppConfig):
    """Zálohy bez vlastních modelů; stav drží soubor v datové složce."""

    name = "backups"
    verbose_name = "Zálohy"
