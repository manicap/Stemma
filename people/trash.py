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
from django.core.exceptions import (
    ObjectDoesNotExist,
    PermissionDenied,
    ValidationError,
)
from django.db.models import Q

from common.choices import AccessLevel
from common.permissions import can_view_access_level, can_view_all_trash
from events.models import Event
from events.selectors import get_trashed_life_events
from events.use_cases import purge_trashed_life_event
from health.models import HealthRecord
from health.use_cases import list_trashed_health_records
from materials.selectors import (
    get_event_purge_links,
    get_relationship_purge_links,
)
from places.models import PersonGraveSite, Residence

from .derived_selectors import get_visible_person_presentations
from .identity import person_identity_suffix
from .models import Person, Relationship
from .place_record_cards import RECORD_KINDS, RecordKind
from .use_cases import (
    PERSON_PARENT_TYPE_CODES,
    PERSON_RELATIONSHIP_TYPE_CODES,
    purge_trashed_relationship,
)

__all__ = (
    "TRASH_KIND_EVENT",
    "TRASH_KIND_HEALTH",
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
TRASH_KIND_HEALTH = "health"
HEALTH_PERMISSION = "health.delete_healthrecord"

_KIND_SLUGS = {
    TRASH_KIND_EVENT: "udalost",
    TRASH_KIND_RELATIONSHIP: "vazba",
    TRASH_KIND_HEALTH: "zdravotni-zaznam",
} | {slug: kind.trash_slug for slug, kind in RECORD_KINDS.items()}


@dataclass(frozen=True, slots=True)
class TrashAccess:
    actor: AbstractBaseUser
    events: bool
    relationships: bool
    health: bool
    # Druhy z RECORD_KINDS (bydliště, vazby na hrob), které actor smí měnit.
    records: tuple[RecordKind, ...]
    sees_all: bool

    @property
    def any(self) -> bool:
        return bool(
            self.events or self.relationships or self.health or self.records
        )


@dataclass(frozen=True, slots=True)
class TrashPerson:
    """Osoba v položce koše s identifikační příponou (jmenovci)."""

    person: Person
    suffix: str


@dataclass(frozen=True, slots=True)
class TrashItem:
    kind: str
    kind_label: str
    object: Event | Relationship | HealthRecord | Residence | PersonGraveSite
    title: str
    people: tuple[TrashPerson, ...]
    owner: AbstractBaseUser | None
    is_own: bool
    purge_blocked: bool = False
    attachment_count: int = 0
    source_count: int = 0

    @property
    def pk(self) -> int:
        return self.object.pk

    @property
    def kind_slug(self) -> str:
        return _KIND_SLUGS[self.kind]

    @property
    def purgeable(self) -> bool:
        """Zdravotní záznam nelze trvale smazat (ACP-011, doplněk A)."""

        return self.kind != TRASH_KIND_HEALTH and not self.purge_blocked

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
        health=current_actor.has_perm(HEALTH_PERMISSION),
        records=tuple(
            kind
            for kind in RECORD_KINDS.values()
            if current_actor.has_perm(kind.change_permission)
        ),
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
    queryset = (
        get_trashed_life_events(actor=access.actor, own_only=own_only)
        .select_related("event_type", "deleted_by")
        .prefetch_related("participants__person", "participants__role")
    )
    events = list(queryset.order_by("-deleted_at", "-pk"))
    links = get_event_purge_links(
        actor=access.actor,
        event_ids=[event.pk for event in events],
    )
    items = []
    for event in events:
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
                purge_blocked=links[event.pk].blocked,
                attachment_count=links[event.pk].attachments,
                source_count=links[event.pk].sources,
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
    )
    if own_only or not access.sees_all:
        queryset = queryset.filter(deleted_by=access.actor)
    relationships = list(queryset.order_by("-deleted_at", "-pk"))
    links = get_relationship_purge_links(
        actor=access.actor,
        relationship_ids=[item.pk for item in relationships],
    )
    items = []
    for relationship in relationships:
        code = relationship.relationship_type.code
        if code == "partner":
            title = "Partnerství"
        elif code == "biological_parent":
            # person_a je rodič, person_b dítě
            title = "Rodič a dítě"
        elif code == "guardian":
            title = "Poručník a svěřenec"
        elif code in PERSON_PARENT_TYPE_CODES:
            title = f"{relationship.relationship_type.name} a dítě"
        else:
            title = relationship.relationship_type.name
            if code == "other" and relationship.note.strip():
                title = f"{title}: {relationship.note.strip()}"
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
                purge_blocked=links[relationship.pk].blocked,
                attachment_count=links[relationship.pk].attachments,
                source_count=links[relationship.pk].sources,
            )
        )
    return items


def _health_items(
    access: TrashAccess,
    *,
    own_only: bool,
    suffixes: dict[int, str],
) -> list[TrashItem]:
    queryset = list_trashed_health_records(actor=access.actor)
    if own_only:
        queryset = queryset.filter(deleted_by=access.actor)
    items = []
    for record in queryset:
        title = record.record_type.name
        if record.title:
            title = f"{title}: {record.title}"
        items.append(
            TrashItem(
                kind=TRASH_KIND_HEALTH,
                kind_label="Zdravotní záznam",
                object=record,
                title=title,
                people=(
                    TrashPerson(
                        record.person,
                        suffixes.get(record.person.pk, ""),
                    ),
                ),
                owner=record.deleted_by,
                is_own=record.deleted_by_id == access.actor.pk,
            )
        )
    return items


def _record_items(
    access: TrashAccess,
    kind: RecordKind,
    *,
    own_only: bool,
    suffixes: dict[int, str],
) -> list[TrashItem]:
    levels = _visible_levels(access.actor)
    queryset = kind.model.objects.filter(
        deleted_at__isnull=False,
        access_level__in=levels,
        person__access_level__in=levels,
        **{f"{field}__in": levels for field in kind.trash_access_fields},
    ).select_related("person", "deleted_by", *kind.trash_relations)
    if own_only or not access.sees_all:
        queryset = queryset.filter(deleted_by=access.actor)
    records = list(queryset.order_by("-deleted_at", "-pk"))
    links = kind.purge_links(
        actor=access.actor,
        record_ids=[record.pk for record in records],
    )
    descriptions = {
        record.pk: kind.describe(record, levels) for record in records
    }
    return [
        TrashItem(
            kind=kind.slug,
            kind_label=kind.trash_label,
            object=record,
            title=descriptions[record.pk].get(
                "trash_title", descriptions[record.pk]["title"]
            ),
            people=(
                TrashPerson(record.person, suffixes.get(record.person_id, "")),
            ),
            owner=record.deleted_by,
            is_own=record.deleted_by_id == access.actor.pk,
            purge_blocked=links[record.pk].blocked,
            attachment_count=links[record.pk].attachments,
            source_count=links[record.pk].sources,
        )
        for record in records
    ]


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
    if access.health:
        items.extend(
            _health_items(access, own_only=own_only, suffixes=suffixes)
        )
    for kind in access.records:
        items.extend(
            _record_items(access, kind, own_only=own_only, suffixes=suffixes)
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

    for item in get_trash_items(actor=actor):
        if item.kind == kind and item.pk == pk:
            return item
    raise LookupError


def empty_own_trash(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[int, int, int]:
    """Trvale smaž vše, co actor sám smazal.

    Vrátí (smazáno, ponecháno, zdravotní záznamy). Každá položka se maže ve
    vlastní transakci (use-case). Položky napojené na materiály, ke kterým
    actor nemá přístup, i ty, které se smazat nepodaří, zůstanou v koši.
    Zdravotní záznamy se nemažou nikdy a počítají se zvlášť. Koše ostatních
    uživatelů se nedotkne ani admin.
    """

    purged = 0
    failed = 0
    health = 0
    for item in get_trash_items(actor=actor, own_only=True, identities=False):
        if item.kind == TRASH_KIND_HEALTH:
            health += 1
            continue
        if item.purge_blocked:
            failed += 1
            continue
        try:
            if item.kind == TRASH_KIND_EVENT:
                purge_trashed_life_event(event=item.object, actor=actor)
            elif item.kind in RECORD_KINDS:
                RECORD_KINDS[item.kind].purge(record=item.object, actor=actor)
            else:
                purge_trashed_relationship(
                    relationship=item.object,
                    actor=actor,
                )
        except (ValidationError, ObjectDoesNotExist):
            failed += 1
        else:
            purged += 1
    return purged, failed, health
