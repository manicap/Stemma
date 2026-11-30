"""Drobné pomocné funkce pro české texty."""

__all__ = ("czech_plural",)


def czech_plural(count: int, one: str, few: str, many: str) -> str:
    """Vyber tvar podle počtu: 1 → ``one``, 2–4 → ``few``, jinak ``many``."""

    if count == 1:
        return one
    if 2 <= count <= 4:
        return few
    return many
