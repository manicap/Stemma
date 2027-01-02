from django import template

from common.date_text import format_partial_date, format_record_date

register = template.Library()


@register.filter
def record_date(record, unknown="Datum neuvedeno"):
    """Datum záznamu; původní zápis jen tehdy, když datum chybí."""

    return format_record_date(record, unknown)


@register.filter
def original_date_extra(record):
    """Původní zápis jako doplněk vedle zobrazeného data."""

    if not format_partial_date(record):
        return ""
    return (record.original_date_text or "").strip()
