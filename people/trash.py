"""Osobní koš uživatele: čtecí dotazy a hromadné vysypání.

Koš není součástí karty osoby. Každý uživatel vidí jen to, co sám smazal
(``deleted_by``); koše ostatních uživatelů smí zatím vidět jen admin
(``common.permissions.can_view_all_trash``). Položka mimo dosah actora se
chová jako neexistující.
"""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Exists, OuterRef, Q

from common.choices import AccessLevel
from common.permissions import can_view_access_level, can_view_all_trash
from events.life_events import LIFE_EVENT_KINDS
from events.models import Event, EventParticipant
from events.use_cases import purge_trashed_life_event
from materials.models import (
    EventAttachment,
    EventSource,
    RelationshipAttachment,
    RelationshipSource,
)

from .derived_selectors import get_visible_person_presentations
from .identity import person_identity_suffix
from .models import Person, Relationship
from .use_cases import (
    PERSON_RELATIONSHIP_TYPE_CODES,
    purge_trashed_relationship,
)

__all__ = (
    "TRASH_KIND_EVENT",
    "TRASH_KIND_RELATIONSHIP",
    "TrashItem",
    "TrashPerson",
    "empty_own_trash",
    "get_trash_item",
    "get_trash_items",
    "trash_access",
)

EVENT_PERMISSION = "events.change_event"
RELATIONSHIP_PERMISSION = "people.change_relationship"

TRASH_KIND_EVENT = "event"
TRASH_KIND_RELATIONSHIP = "relationship"


@dataclass(frozen=True, slots=True)
class TrashAccess:
    actor: AbstractBaseUser
    events: bool
    relationships: bool
    sees_all: bool

    @property
    def any(self) -> bool:
        return self.events or self.relationships


@dataclass(frozen=True, slots=True)
class TrashPerson:
    """Osoba v položce koše s identifikační příponou (jmenovci)."""

    person: Person
    suffix: str


@dataclass(frozen=True, slots=True)
class TrashItem:
    kind: str
    kind_label: str
    object: Event | Relationship
    title: str
    people: tuple[TrashPerson, ...]
    owner: AbstractBaseUser | None
    is_own: bool
    purge_blocked: bool = False

    @property
    def pk(self) -> int:
        return self.object.pk

    @property
    def kind_slug(self) -> str:
        return "udalost" if self.kind == TRASH_KIND_EVENT else "vazba"

    @property
    def deleted_at(self):
        return self.object.deleted_at

    @property
    def deletion_reason(self) -> str:
        return self.object.deletion_reason

    @property
    def was_archived(self) -> bool:
        return self.object.archived_at is not None


def trash_access(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> TrashAccess | None:
    """Vrať, co actor v koši smí; ``None`` pro anonyma a bez oprávnění."""

    user_model = get_user_model()
    if (
        not isinstance(actor, user_model)
        or not getattr(actor, "is_authenticated", False)
        or getattr(actor, "pk", None) is None
    ):
        return None
    try:
        current_actor = user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist:
        return None
    if not current_actor.is_active:
        return None
    access = TrashAccess(
        actor=current_actor,
        events=current_actor.has_perm(EVENT_PERMISSION),
        relationships=current_actor.has_perm(RELATIONSHIP_PERMISSION),
        sees_all=can_view_all_trash(actor=current_actor),
    )
    return access if access.any else None


def _visible_levels(actor: AbstractBaseUser) -> tuple[str, ...]:
    return tuple(
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=level)
    )


def _identity_suffixes(
    access: TrashAccess,
    *,
    identities: bool,
) -> dict[int, str]:
    """Přípony jmenovců z jednoho actor-aware zdroje (bez dotazu na položku)."""

    if not identities:
        return {}
    return {
        item.person.pk: person_identity_suffix(item.facts)
        for item in get_visible_person_presentations(actor=access.actor)
    }


def _event_items(
    access: TrashAccess,
    *,
    own_only: bool,
    suffixes: dict[int, str],
) -> list[TrashItem]:
    levels = _visible_levels(access.actor)
    hidden_event_ids = EventParticipant.objects.exclude(
        person__access_level__in=levels
    ).values("event_id")
    queryset = (
        Event.objects.filter(
            deleted_at__isnull=False,
            event_type__is_system=True,
            event_type__code__in=[kind.code for kind in LIFE_EVENT_KINDS],
            access_level__in=levels,
        )
        .exclude(pk__in=hidden_event_ids)
        .select_related("event_type", "deleted_by")
        .prefetch_related("participants__person", "participants__role")
        .annotate(
            purge_blocked=Exists(
                EventAttachment.objects.filter(event=OuterRef("pk"))
            )
            | Exists(EventSource.objects.filter(event=OuterRef("pk")))
        )
    )
    if own_only or not access.sees_all:
        queryset = queryset.filter(deleted_by=access.actor)
    items = []
    for event in queryset.order_by("-deleted_at", "-pk"):
        title = event.event_type.name
        if event.title:
            title = f"{title}: {event.title}"
        items.append(
            TrashItem(
                kind=TRASH_KIND_EVENT,
                kind_label="Událost",
                object=event,
                title=title,
                people=tuple(
                    TrashPerson(
                        participant.person,
                        suffixes.get(participant.person.pk, ""),
                    )
                    for participant in event.participants.all()
                ),
                owner=event.deleted_by,
                is_own=event.deleted_by_id == access.actor.pk,
                purge_blocked=bool(event.purge_blocked),
            )
        )
    return items


def _relationship_items(
    access: TrashAccess,
    *,
    own_only: bool,
    suffixes: dict[int, str],
) -> list[TrashItem]:
    levels = _visible_levels(access.actor)
    queryset = Relationship.objects.filter(
        Q(deleted_at__isnull=False),
        relationship_type__code__in=PERSON_RELATIONSHIP_TYPE_CODES,
        relationship_type__is_system=True,
        access_level__in=levels,
        person_a__access_level__in=levels,
        person_b__access_level__in=levels,
    ).select_related(
        "relationship_type", "person_a", "person_b", "deleted_by"
    ).annotate(
        purge_blocked=Exists(
            RelationshipAttachment.objects.filter(
                relationship=OuterRef("pk")
            )
        )
        | Exists(
            RelationshipSource.objects.filter(relationship=OuterRef("pk"))
        )
    )
    if own_only or not access.sees_all:
        queryset = queryset.filter(deleted_by=access.actor)
    items = []
    for relationship in queryset.order_by("-deleted_at", "-pk"):
        if relationship.relationship_type.code == "partner":
            title = "Partnerství"
        else:
            # person_a je rodič, person_b dítě
            title = "Rodič a dítě"
        people = tuple(
            TrashPerson(person, suffixes.get(person.pk, ""))
            for person in (relationship.person_a, relationship.person_b)
        )
        items.append(
            TrashItem(
                kind=TRASH_KIND_RELATIONSHIP,
                kind_label="Vazba",
                object=relationship,
                title=title,
                people=people,
                owner=relationship.deleted_by,
                is_own=relationship.deleted_by_id == access.actor.pk,
                purge_blocked=bool(relationship.purge_blocked),
            )
        )
    return items


def get_trash_items(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    own_only: bool = False,
    identities: bool = True,
) -> list[TrashItem]:
    """Vrať položky koše dostupné actorovi, nejnověji smazané první.

    Osoby nesou identifikační příponu (římské pořadí, rok narození podle
    viditelnosti) z jednoho cachovaného zdroje; ``identities=False`` ji
    vynechá. Selže jednotně (``PermissionDenied``) bez přihlášení či
    oprávnění.
    """

    access = trash_access(actor=actor)
    if access is None:
        raise PermissionDenied("Koš není dostupný.")
    suffixes = _identity_suffixes(access, identities=identities)
    items: list[TrashItem] = []
    if access.events:
        items.extend(
            _event_items(access, own_only=own_only, suffixes=suffixes)
        )
    if access.relationships:
        items.extend(
            _relationship_items(access, own_only=own_only, suffixes=suffixes)
        )
    items.sort(key=lambda item: (item.deleted_at, item.pk), reverse=True)
    return items


def get_trash_item(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    kind: str,
    pk: int,
) -> TrashItem:
    """Vrať jednu položku koše, nebo selži jednotně (``LookupError``)."""

    for item in get_trash_items(actor=actor, identities=False):
        if item.kind == kind and item.pk == pk:
            return item
    raise LookupError


def empty_own_trash(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[int, int]:
    """Trvale smaž vše, co actor sám smazal; vrať (smazáno, nelze smazat).

    Každá položka se maže ve vlastní transakci (use-case). Položky
    s přílohami nebo zdroji i ty, které se smazat nepodaří, zůstanou v koši
    a ostatní se smažou. Koše ostatních uživatelů se nedotkne ani admin.
    """

    purged = 0
    failed = 0
    for item in get_trash_items(actor=actor, own_only=True, identities=False):
        if item.purge_blocked:
            failed += 1
            continue
        try:
            if item.kind == TRASH_KIND_EVENT:
                purge_trashed_life_event(event=item.object, actor=actor)
            else:
                purge_trashed_relationship(
                    relationship=item.object,
                    actor=actor,
                )
        except (ValidationError, Event.DoesNotExist, Relationship.DoesNotExist):
            failed += 1
        else:
            purged += 1
    return purged, failed
