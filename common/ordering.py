"""Řazení záznamů podle neúplného data."""

from django.db.models import F
from django.db.models.functions import Coalesce

__all__ = ("partial_date_ordering",)


def partial_date_ordering(prefix: str = "") -> tuple:
    """Řaď podle začátku; období jen s koncem podle konce.

    Neznámé datum nemá ani jednu mez a zůstává mimo známá data.
    """

    start, end = f"{prefix}sort_date", f"{prefix}sort_date_end"
    return (Coalesce(F(start), F(end)).asc(), F(end).asc())
