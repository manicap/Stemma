"""Správa vedlejších účastníků události (svědek, kmotr, ...).

Hlavní role tudy měnit nejde. Podmínky jsou stejné jako u úpravy události:
``events.change_event`` na kartě hlavní osoby, viditelná aktivní událost a
všichni její účastníci viditelní (bod 204 v docs/06).
"""

from collections.abc import Iterable

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.db.models import QuerySet

from common.permissions import can_view_access_level
from people.models import Person

from .life_events import principal_role_code
from .models import Event, EventParticipant, ParticipantRole
from .services import EventParticipantInput, replace_event_participants
# Sdílené autorizační kroky zápisu událostí jsou interní detail aplikace.
from .use_cases import (
    _authorize_person,
    _load_event_context,
    _load_person,
    _raise_life_event_error,
    _require_actor,
)

__all__ = (
    "add_event_participant",
    "get_event_participant_for_change",
    "get_offered_participant_roles",
    "remove_event_participant",
    "update_event_participant",
)

# Rodičovství eviduje vztah, proto se role rodiče nenabízí u žádného typu.
_NOT_OFFERED_ROLES = frozenset({"parent"})
_NOT_OFFERED_ROLES_BY_TYPE = {
    "other": frozenset({"child", "spouse", "godparent"}),
}


def get_offered_participant_roles(
    event: Event,
) -> QuerySet[ParticipantRole]:
    """Vedlejší role, které lze u události zapsat."""

    code = event.event_type.code
    return (
        ParticipantRole.objects.filter(
            is_active=True,
            event_type_rules__event_type_id=event.event_type_id,
            event_type_rules__is_active=True,
        )
        .exclude(
            code__in={principal_role_code(code)}
            | _NOT_OFFERED_ROLES
            | _NOT_OFFERED_ROLES_BY_TYPE.get(code, frozenset())
        )
        .order_by("event_type_rules__sort_order", "sort_order", "pk")
    )


def _load_context(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[AbstractBaseUser, Event, list[EventParticipant]]:
    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=None,
    )
    return current_actor, candidate, participants


def _side_participant(
    *,
    event: Event,
    participants: Iterable[EventParticipant],
    participant_id: int,
) -> EventParticipant:
    """Hlavní, cizí i neexistující účastník selžou stejně."""

    principal_code = principal_role_code(event.event_type.code)
    for participant in participants:
        if (
            participant.pk == participant_id
            and participant.role.code != principal_code
        ):
            return participant
    raise EventParticipant.DoesNotExist


def _offered_role(event: Event, role: ParticipantRole | None) -> ParticipantRole:
    offered = (
        get_offered_participant_roles(event)
        .filter(pk=getattr(role, "pk", None))
        .first()
    )
    if offered is None:
        _raise_life_event_error(
            "role",
            "Tuto roli u této události nelze použít.",
            "participant_role_not_offered",
        )
    return offered


def _participant_person(
    *,
    person: Person | None,
    event: Event,
    participants: Iterable[EventParticipant],
    actor: AbstractBaseUser,
) -> Person:
    current = (
        Person.objects.select_for_update()
        .filter(pk=getattr(person, "pk", None))
        .first()
    )
    if (
        current is None
        or current.archived_at is not None
        or current.deleted_at is not None
        or not can_view_access_level(
            actor=actor,
            access_level=current.access_level,
        )
    ):
        _raise_life_event_error(
            "counterpart",
            "Vybranou osobu nelze pro tuto událost použít.",
            "event_participant_unavailable",
        )
    principal_code = principal_role_code(event.event_type.code)
    if any(
        item.person_id == current.pk and item.role.code == principal_code
        for item in participants
    ):
        _raise_life_event_error(
            "counterpart",
            "Hlavní osobu události nelze přidat v další roli.",
            "event_participant_is_principal",
        )
    return current


def _save(
    *,
    event: Event,
    kept: Iterable[EventParticipant],
    changed: EventParticipantInput | None = None,
) -> None:
    inputs = [
        EventParticipantInput(
            person=item.person, role=item.role, note=item.note
        )
        for item in kept
    ]
    if changed is not None:
        if any(
            item.person.pk == changed.person.pk
            and item.role.pk == changed.role.pk
            for item in inputs
        ):
            _raise_life_event_error(
                "role",
                "Tato osoba už u události v této roli je.",
                "duplicate_event_person_role",
            )
        inputs.append(changed)
    replace_event_participants(
        event=event,
        participants=inputs,
        require_complete=True,
    )


@transaction.atomic
def get_event_participant_for_change(
    *,
    person: Person,
    event: Event,
    participant_id: int,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[Event, EventParticipant]:
    """Vrať událost a jejího vedlejšího účastníka, kterého actor smí měnit."""

    _actor, candidate, participants = _load_context(
        person=person, event=event, actor=actor
    )
    return candidate, _side_participant(
        event=candidate,
        participants=participants,
        participant_id=participant_id,
    )


@transaction.atomic
def add_event_participant(
    *,
    person: Person,
    event: Event,
    participant: Person | None,
    role: ParticipantRole | None,
    actor: AbstractBaseUser | AnonymousUser,
    note: str = "",
) -> None:
    """Přidej události viditelnou aktivní osobu v povolené vedlejší roli."""

    current_actor, candidate, participants = _load_context(
        person=person, event=event, actor=actor
    )
    _save(
        event=candidate,
        kept=participants,
        changed=EventParticipantInput(
            person=_participant_person(
                person=participant,
                event=candidate,
                participants=participants,
                actor=current_actor,
            ),
            role=_offered_role(candidate, role),
            note=note.strip(),
        ),
    )


@transaction.atomic
def update_event_participant(
    *,
    person: Person,
    event: Event,
    participant_id: int,
    role: ParticipantRole | None,
    actor: AbstractBaseUser | AnonymousUser,
    note: str = "",
) -> None:
    """Změň roli a poznámku; osoba se nemění.

    Účastníka s rolí, která se už nenabízí, lze jen odebrat.
    """

    _actor, candidate, participants = _load_context(
        person=person, event=event, actor=actor
    )
    current = _side_participant(
        event=candidate,
        participants=participants,
        participant_id=participant_id,
    )
    if not get_offered_participant_roles(candidate).filter(
        pk=current.role_id
    ).exists():
        raise EventParticipant.DoesNotExist
    _save(
        event=candidate,
        kept=[item for item in participants if item.pk != current.pk],
        changed=EventParticipantInput(
            person=current.person,
            role=_offered_role(candidate, role),
            note=note.strip(),
        ),
    )


@transaction.atomic
def remove_event_participant(
    *,
    person: Person,
    event: Event,
    participant_id: int,
    actor: AbstractBaseUser | AnonymousUser,
) -> None:
    """Odeber vedlejšího účastníka; ostatní zůstanou beze změny."""

    _actor, candidate, participants = _load_context(
        person=person, event=event, actor=actor
    )
    current = _side_participant(
        event=candidate,
        participants=participants,
        participant_id=participant_id,
    )
    _save(
        event=candidate,
        kept=[item for item in participants if item.pk != current.pk],
    )
