"""Actor-aware read selectors for events."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import (
    Case,
    CharField,
    F,
    Q,
    QuerySet,
    Value,
    When,
)

from common.choices import AccessLevel
from common.ordering import partial_date_ordering
from common.permissions import (
    can_view_access_level,
    can_view_all_trash,
    require_active_actor_permission,
)
from people.models import Person
from people.selectors import get_visible_people, get_visible_person

from .life_events import LIFE_EVENT_KINDS, get_life_event_kind
from .models import Event, EventParticipant

__all__ = (
    "get_archived_person_event",
    "get_archived_person_events",
    "get_trashed_life_events",
    "get_visible_archived_life_events",
    "get_visible_event_participants",
    "get_visible_person_event",
    "get_visible_person_life_events",
    "get_visible_person_events",
    "get_visible_person_life_event",
)

def _load_visible_person(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> Person:
    if getattr(person, "pk", None) is None:
        raise ValidationError(
            {
                "person": ValidationError(
                    "Osoba musí být uložená v databázi.",
                    code="person_unsaved",
                )
            }
        )
    try:
        return get_visible_person(person_id=person.pk, actor=actor)
    except Person.DoesNotExist as error:
        raise PermissionDenied(
            "Nemáte oprávnění zobrazit tuto osobu."
        ) from error


def get_visible_person_events(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> QuerySet[Event]:
    """Return active events visible through one visible person's participation."""

    current_person = _load_visible_person(person=person, actor=actor)
    visible_levels = tuple(
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=level)
    )
    return (
        Event.objects.filter(
            participants__person=current_person,
            access_level__in=visible_levels,
            archived_at__isnull=True,
            deleted_at__isnull=True,
        )
        .select_related("event_type")
        .annotate(
            presentation_place_name=Case(
                When(
                    place__access_level__in=visible_levels,
                    place__deleted_at__isnull=True,
                    then=F("place__name"),
                ),
                default=Value(None),
                output_field=CharField(),
            )
        )
        .distinct()
        .order_by(*partial_date_ordering(), "pk")
    )


def get_visible_person_life_event(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    event_type_code: str,
) -> Event | None:
    """Return the visible once-per-person life event of the person.

    Repeatable types may have several events and are rejected here; use
    ``get_visible_person_life_events`` for them.
    """

    kind = get_life_event_kind(event_type_code)
    if kind is None or kind.repeatable:
        raise ValidationError(
            {
                "event_type": ValidationError(
                    "Pro tento typ události nelze určit jedinou událost.",
                    code="life_event_type_unsupported",
                )
            }
        )
    return get_visible_person_life_events(
        person=person,
        actor=actor,
        event_type_code=event_type_code,
    ).first()


def get_visible_person_life_events(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    event_type_code: str,
) -> QuerySet[Event]:
    """Return visible life events of one supported type owned by the person."""

    kind = get_life_event_kind(event_type_code)
    if kind is None:
        raise ValidationError(
            {
                "event_type": ValidationError(
                    "Tento typ životní události není podporován.",
                    code="life_event_type_unsupported",
                )
            }
        )
    return get_visible_person_events(person=person, actor=actor).filter(
        event_type__code=event_type_code,
        event_type__is_system=True,
        participants__person_id=person.pk,
        participants__role__code=kind.role_code,
    )


def get_visible_person_event(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    event_id: int,
) -> Event:
    """Return one event visible through the person's participation.

    Missing, hidden, archived, deleted and non-participant cases all end in
    the same ``Event.DoesNotExist``.
    """

    return get_visible_person_events(person=person, actor=actor).get(
        pk=event_id
    )


def get_visible_event_participants(
    *,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> list[EventParticipant]:
    """Return participants whose person is visible to the actor.

    Hidden participants are omitted without a trace. Order follows the
    ``EventParticipant`` default ordering (role order, then name).
    """

    visible_people = get_visible_people(actor=actor)
    return list(
        EventParticipant.objects.filter(
            event_id=event.pk,
            person__in=visible_people.values("pk"),
        ).select_related("person", "role")
    )


def _visible_levels(actor: AbstractBaseUser) -> tuple[str, ...]:
    return tuple(
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=level)
    )


def _require_event_manager(
    actor: AbstractBaseUser | AnonymousUser,
    denial_message: str,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission="events.change_event",
        denial_message=denial_message,
    )


def _archived_life_events(
    actor: AbstractBaseUser,
    **participant_filter: object,
) -> QuerySet[Event]:
    """Politika archivu událostí pro již ověřeného správce událostí."""

    owns_life_event = Q()
    for kind in LIFE_EVENT_KINDS:
        owns_life_event |= Q(
            event_type__code=kind.code,
            participants__role__code=kind.role_code,
        )
    hidden_event_ids = (
        EventParticipant.objects.exclude(
            person__in=get_visible_people(actor=actor)
        )
        .values("event_id")
    )
    return Event.objects.filter(
        owns_life_event,
        # Musí být ve stejném filter() jako role: týž řádek účastníka.
        **participant_filter,
        event_type__is_system=True,
        access_level__in=_visible_levels(actor),
        archived_at__isnull=False,
        deleted_at__isnull=True,
    ).exclude(pk__in=hidden_event_ids)


def get_visible_archived_life_events(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> QuerySet[Event]:
    """Return every archived life event the actor may see in event archives.

    Same policy as ``get_archived_person_events`` without the person filter.
    """

    current_actor = _require_event_manager(
        actor, "K archivu událostí nemáte oprávnění."
    )
    # Společná událost má dvě hlavní osoby; bez distinct by se opakovala.
    return _archived_life_events(current_actor).distinct()


def get_trashed_life_events(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    own_only: bool = False,
) -> QuerySet[Event]:
    """Return trashed life events in the actor's trash (admin sees all)."""

    current_actor = _require_event_manager(actor, "Koš není dostupný.")
    levels = _visible_levels(current_actor)
    hidden_event_ids = EventParticipant.objects.exclude(
        person__access_level__in=levels
    ).values("event_id")
    queryset = Event.objects.filter(
        deleted_at__isnull=False,
        event_type__is_system=True,
        event_type__code__in=[kind.code for kind in LIFE_EVENT_KINDS],
        access_level__in=levels,
    ).exclude(pk__in=hidden_event_ids)
    if own_only or not can_view_all_trash(actor=current_actor):
        queryset = queryset.filter(deleted_by=current_actor)
    return queryset


def get_archived_person_events(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> QuerySet[Event]:
    """Return archived life events of one visible person for managers only.

    Requires ``events.change_event``. Events with a participant the actor
    cannot see are omitted (restoring them would fail closed anyway).
    """

    current_actor = _require_event_manager(
        actor, "K archivu událostí nemáte oprávnění."
    )
    current_person = _load_visible_person(person=person, actor=current_actor)
    visible_levels = _visible_levels(current_actor)
    return (
        _archived_life_events(
            current_actor, participants__person=current_person
        )
        .select_related("event_type")
        .annotate(
            presentation_place_name=Case(
                When(
                    place__access_level__in=visible_levels,
                    place__deleted_at__isnull=True,
                    then=F("place__name"),
                ),
                default=Value(None),
                output_field=CharField(),
            )
        )
        .order_by("-archived_at", "-pk")
        .distinct()
    )


def get_archived_person_event(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    event_id: int,
) -> Event:
    """Return one archived event for restore confirmation or fail closed."""

    return get_archived_person_events(person=person, actor=actor).get(
        pk=event_id
    )
