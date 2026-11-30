"""Systémové kontroly nasazení (spouští se přes ``manage.py check --deploy``)."""

from django.conf import settings
from django.core.checks import Error, register

from . import permissions


@register(deploy=True)
def check_no_temporary_trash_admin_in_production(app_configs, **kwargs):
    """V produkci nesmí fungovat dočasný demo správce koše."""

    if settings.DEBUG or not permissions._TEMPORARY_TRASH_ADMIN_USERNAMES:
        return []
    return [
        Error(
            "Dočasné pravidlo demo správce koše je stále aktivní.",
            hint=(
                "Seznam _TEMPORARY_TRASH_ADMIN_USERNAMES v common/permissions.py "
                "musí být před nasazením do produkce prázdný. V produkci "
                "nesmí existovat demo účty; koše všech smí spravovat jen "
                "superuser."
            ),
            id="common.E001",
        )
    ]
