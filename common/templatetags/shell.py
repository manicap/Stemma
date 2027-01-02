"""Pomocné filtry aplikačního rámce (navigace a nabídka účtu)."""

from django import template

register = template.Library()


@register.filter
def is_section(namespace, name: str) -> bool:
    """Je otevřená sekce aplikace ``name``?"""

    return namespace == name


@register.filter
def user_initials(user) -> str:
    """Iniciály uživatele, bez jména první dvě písmena přihlašovacího jména."""

    initials = user.first_name.strip()[:1] + user.last_name.strip()[:1]
    return (initials or user.get_username()[:2]).upper()
