"""Systémové kontroly nasazení (spouští se přes ``manage.py check --deploy``)."""

from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.checks import Error, register
from django.db import DatabaseError, connection

# Společná předpona účtů z ``bootstrap_demo_accounts`` a ``seed_demo_data``.
DEMO_USERNAME_PREFIX = "stemma-demo-"


def _database_file_is_missing() -> bool:
    """Před prvním nasazením databáze není a kontrola ji nesmí založit."""

    if connection.vendor != "sqlite" or connection.is_in_memory_db():
        return False
    return not Path(connection.settings_dict["NAME"]).exists()


@register(deploy=True)
def check_no_demo_accounts_in_production(app_configs, **kwargs):
    """V produkční databázi nesmí existovat demo účet, ani neaktivní."""

    if settings.DEBUG or _database_file_is_missing():
        return []
    user_model = get_user_model()
    try:
        if (
            user_model._meta.db_table
            not in connection.introspection.table_names()
        ):
            return []
        exists = user_model._default_manager.filter(
            username__startswith=DEMO_USERNAME_PREFIX
        ).exists()
    except DatabaseError:
        return [
            Error(
                "Databázi se nepodařilo přečíst.",
                hint="Zkontrolujte cestu, práva a stav databázového souboru.",
                id="common.E003",
            )
        ]
    if not exists:
        return []
    return [
        Error(
            "V produkční databázi existuje demo účet.",
            hint=(
                f"Účty začínající na {DEMO_USERNAME_PREFIX} patří jen do "
                "lokálního vývoje. Nasazujte s prázdnou databází bez "
                "ukázkových dat."
            ),
            id="common.E002",
        )
    ]
