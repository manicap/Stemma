"""Výběr existujícího hrobového místa a jeho popis bez úniku údajů."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.db.models import QuerySet

from people.search_selectors import normalize_person_search_text

from .models import GraveSite
from .place_selectors import get_visible_access_levels

__all__ = (
    "describe_grave_site",
    "get_selectable_grave_sites",
    "search_selectable_grave_sites",
)


def describe_grave_site(
    grave_site: GraveSite,
    levels: tuple[str, ...],
) -> tuple[str, tuple[str, ...]]:
    """Vrať název a doplňující řádky; skryté místo se vynechá beze stopy."""

    place = grave_site.place
    names = [
        value.strip()
        for value in (
            grave_site.cemetery_name,
            grave_site.location_text,
            place.name
            if place is not None
            and place.deleted_at is None
            and place.access_level in levels
            else "",
        )
        if value.strip()
    ]
    # Shodný název hřbitova a místa se uvádí jen jednou.
    names = list(dict.fromkeys(names))
    position = " · ".join(
        f"{label} {value}"
        for label, value in (
            ("Oddíl", grave_site.section),
            ("Řada", grave_site.row),
            ("Hrob", grave_site.grave_number),
        )
        if value
    )
    title = names[0] if names else "Hrobové nebo pamětní místo"
    return title, tuple(
        line for line in (", ".join(names[1:]), position) if line
    )


def get_selectable_grave_sites(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> QuerySet[GraveSite]:
    """Viditelná hrobová místa, která nejsou archivovaná ani smazaná."""

    return GraveSite.objects.filter(
        access_level__in=get_visible_access_levels(actor),
        archived_at__isnull=True,
        deleted_at__isnull=True,
    ).select_related("grave_site_type", "place")


def search_selectable_grave_sites(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    query: str = "",
) -> list[dict[str, object]]:
    """Hledej bez diakritiky v hřbitově, lokalitě, oddílu, řadě a čísle.

    Každé slovo dotazu se musí v popisu hrobu vyskytnout. Porovnává se
    v Pythonu, protože tato pole nemají normalizovaný sloupec.
    """

    levels = get_visible_access_levels(actor)
    words = normalize_person_search_text(query).split()
    results = []
    for grave_site in get_selectable_grave_sites(actor=actor):
        title, lines = describe_grave_site(grave_site, levels)
        haystack = normalize_person_search_text(" ".join((title, *lines)))
        if all(word in haystack for word in words):
            results.append(
                {"grave_site": grave_site, "title": title, "lines": lines}
            )
    return results
