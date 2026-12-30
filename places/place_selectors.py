"""Actor-aware čtení katalogu míst."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.db.models import Case, CharField, F, Q, QuerySet, Value, When

from common.choices import AccessLevel
from common.permissions import (
    can_view_access_level,
    require_active_actor_permission,
)
from people.search_selectors import normalize_person_search_text

from .models import Place

__all__ = (
    "PLACE_CHANGE_PERMISSION",
    "RESIDENCE_CHANGE_PERMISSION",
    "actor_has_permission",
    "find_visible_places_by_name",
    "get_selectable_places",
    "get_visible_access_levels",
    "get_visible_places",
    "visible_place_name",
)

PLACE_CHANGE_PERMISSION = "places.change_place"
RESIDENCE_CHANGE_PERMISSION = "places.change_residence"


def actor_has_permission(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    permission: str,
) -> bool:
    """Má čerstvě načtený aktivní actor dané Django oprávnění?"""

    try:
        require_active_actor_permission(
            actor=actor,
            permission=permission,
            denial_message="",
        )
    except PermissionDenied:
        return False
    return True


def get_visible_access_levels(
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[str, ...]:
    """Přístupové úrovně, které actor právě smí vidět."""

    return tuple(
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=level)
    )


def visible_place_name(
    place: Place | None,
    levels: tuple[str, ...],
) -> str:
    """Název místa záznamu, nebo prázdný text, pokud ho actor nevidí."""

    if (
        place is None
        or place.deleted_at is not None
        or place.access_level not in levels
    ):
        return ""
    return place.name


def _present_places(
    places: QuerySet[Place],
    levels: tuple[str, ...],
) -> QuerySet[Place]:
    return (
        places.select_related("place_type")
        .annotate(
            presentation_parent_name=Case(
                When(
                    parent__access_level__in=levels,
                    parent__deleted_at__isnull=True,
                    then=F("parent__name"),
                ),
                default=Value(None),
                output_field=CharField(),
            )
        )
        .order_by("normalized_name", "pk")
    )


def get_visible_places(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    query: str = "",
) -> QuerySet[Place]:
    """Vrať nesmazaná místa viditelná pro actora, volitelně podle názvu.

    Archivovaná místa vidí jen držitel ``places.change_place``. Název
    nadřazeného místa nese ``presentation_parent_name``, a to jen pokud actor
    nadřazené místo smí vidět; jinak je prázdný beze stopy.
    """

    levels = get_visible_access_levels(actor)
    places = Place.objects.filter(
        access_level__in=levels,
        deleted_at__isnull=True,
    )
    if not actor_has_permission(
        actor=actor,
        permission=PLACE_CHANGE_PERMISSION,
    ):
        places = places.filter(archived_at__isnull=True)
    for token in normalize_person_search_text(query).split():
        places = places.filter(normalized_name__contains=token)
    return _present_places(places, levels)


def get_selectable_places(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    current_place_id: int | None = None,
) -> QuerySet[Place]:
    """Vrať místa pro výběr ve formuláři: viditelná a nearchivovaná.

    ``current_place_id`` ponechá v nabídce místo, které upravovaný záznam už
    má, i když bylo mezitím archivováno. Skryté místo nenabídne ani tak.
    """

    levels = get_visible_access_levels(actor)
    return _present_places(
        Place.objects.filter(
            Q(archived_at__isnull=True) | Q(pk=current_place_id),
            access_level__in=levels,
            deleted_at__isnull=True,
        ),
        levels,
    )


def find_visible_places_by_name(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    name: str,
) -> QuerySet[Place]:
    """Vrať actorovi viditelná místa se stejným normalizovaným názvem."""

    normalized = normalize_person_search_text(name)
    if not normalized:
        return Place.objects.none()
    return get_visible_places(actor=actor).filter(normalized_name=normalized)
