"""České tvary podstatných jmen podle počtu."""

from django import template

register = template.Library()


@register.filter
def czech_plural(count: int, forms: str) -> str:
    """Tvar pro 1, 2–4 a ostatní: ``"záznam,záznamy,záznamů"``."""

    one, few, many = forms.split(",")
    if count == 1:
        return one
    return few if 2 <= count <= 4 else many
