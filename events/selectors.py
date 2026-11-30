"""Actor-aware read selectors for events."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Case, CharField, F, QuerySet, Value, When

from common.choices import AccessLevel
from common.permissions import can_view_access_level
from people.models import Person
from people.selectors import get_visible_people, get_visible_person

from .life_events import get_life_event_kind
from .models import Event, EventParticipant

__all__ = (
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
                    place__archived_at__isnull=True,
                    place__deleted_at__isnull=True,
                    then=F("place__name"),
                ),
                default=Value(None),
                output_field=CharField(),
            )
        )
        .distinct()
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
