"""Actor-aware life event write boundary (birth, death, ...)."""

from dataclasses import replace
from typing import NoReturn

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from common.permissions import (
    can_trash_item,
    can_view_access_level,
    can_view_all_trash,
    require_active_actor_permission,
)
from materials.selectors import (
    PURGE_BLOCKED_MESSAGE,
    get_event_purge_links,
)
from people.models import Person
from places.models import Place

from .life_events import (
    LifeEventKind,
    get_life_event_kind,
    once_per_person_role_codes,
)
from .models import Event, EventParticipant, EventType, ParticipantRole
from .services import (
    EventInput,
    EventParticipantInput,
    archive_event,
    create_event,
    purge_event,
    restore_archived_event,
    restore_trashed_event,
    trash_event,
    update_event,
)

__all__ = (
    "archive_person_life_event",
    "create_person_life_event",
    "get_person_life_event_for_restore",
    "get_person_life_event_for_trash",
    "get_trashed_life_event",
    "purge_trashed_life_event",
    "restore_person_life_event",
    "restore_trashed_life_event",
    "trash_person_life_event",
    "get_person_life_event_for_update",
    "update_person_life_event",
)



def _raise_life_event_error(
    key: str,
    message: str,
    code: str,
) -> NoReturn:
    raise ValidationError({key: ValidationError(message, code=code)})


def _permission_for(*, updating: bool) -> str:
    return "events.change_event" if updating else "events.add_event"


def _require_actor(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    updating: bool,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=_permission_for(updating=updating),
        denial_message="K zápisu této události nemáte oprávnění.",
    )


def _load_person(person: Person) -> Person:
    if not isinstance(person, Person) or person.pk is None:
        raise Person.DoesNotExist
    try:
        return Person.objects.select_for_update().get(pk=person.pk)
    except Person.DoesNotExist:
        raise Person.DoesNotExist from None


def _authorize_person(*, person: Person, actor: AbstractBaseUser) -> None:
    if (
        person.archived_at is not None
        or person.deleted_at is not None
        or not can_view_access_level(
            actor=actor,
            access_level=person.access_level,
        )
    ):
        raise Person.DoesNotExist


def _kind_or_error(event_type_code: str) -> LifeEventKind:
    kind = get_life_event_kind(event_type_code)
    if kind is None:
        _raise_life_event_error(
            "event_type",
            "Toto rozhraní tento typ životní události nepodporuje.",
            "life_event_type_unsupported",
        )
    return kind


def _load_life_event_type(event_type_code: str) -> EventType:
    _kind_or_error(event_type_code)
    try:
        return EventType.objects.select_for_update().get(
            code=event_type_code,
            is_system=True,
        )
    except EventType.DoesNotExist:
        _raise_life_event_error(
            "event_type",
            "Požadovaný systémový typ události není dostupný.",
            "life_event_type_unavailable",
        )


def _load_life_event_role(event_type_code: str) -> ParticipantRole:
    role_code = _kind_or_error(event_type_code).role_code
    try:
        return ParticipantRole.objects.select_for_update().get(
            code=role_code,
            is_active=True,
            is_system=True,
        )
    except ParticipantRole.DoesNotExist:
        _raise_life_event_error(
            "participants",
            "Požadovaná systémová role události není dostupná.",
            "life_event_role_unavailable",
        )


def _load_place(place: Place | None) -> Place | None:
    if place is None:
        return None
    if not isinstance(place, Place) or place.pk is None:
        _raise_life_event_error(
            "place",
            "Místo musí být uložené a existovat v databázi.",
            "life_event_place_unsaved",
        )
    try:
        return Place.objects.select_for_update().get(pk=place.pk)
    except Place.DoesNotExist:
        _raise_life_event_error(
            "place",
            "Místo musí být uložené a existovat v databázi.",
            "life_event_place_unsaved",
        )


def _authorize_place(
    *,
    place: Place | None,
    actor: AbstractBaseUser,
    hide_existence: bool,
    current_place_id: int | None = None,
) -> None:
    """Skryté místo odmítni; archivované smí zůstat jen u záznamu, který ho má."""

    if place is None:
        return
    accessible = (
        (place.archived_at is None or place.pk == current_place_id)
        and place.deleted_at is None
        and can_view_access_level(
            actor=actor,
            access_level=place.access_level,
        )
    )
    if accessible:
        return
    if hide_existence:
        raise Event.DoesNotExist
    raise PermissionDenied("K použití tohoto místa nemáte oprávnění.")


def _authorize_event(
    *,
    event: Event,
    person: Person,
    actor: AbstractBaseUser,
    event_type_code: str,
    participants: list[EventParticipant],
    require_archived: bool | None = False,
) -> None:
    expected_role_code = _kind_or_error(event_type_code).role_code
    has_target = any(
        participant.person_id == person.pk
        and participant.role.code == expected_role_code
        for participant in participants
    )
    if (
        (
            require_archived is not None
            and (event.archived_at is not None) != require_archived
        )
        or event.deleted_at is not None
        or event.event_type.code != event_type_code
        or not event.event_type.is_system
        or not has_target
        or not can_view_access_level(
            actor=actor,
            access_level=event.access_level,
        )
    ):
        raise Event.DoesNotExist
    for participant in participants:
        participant_person = participant.person
        if (
            participant_person.archived_at is not None
            or participant_person.deleted_at is not None
            or not can_view_access_level(
                actor=actor,
                access_level=participant_person.access_level,
            )
        ):
            raise Event.DoesNotExist
    _authorize_place(
        place=event.place,
        actor=actor,
        hide_existence=True,
        current_place_id=event.place_id,
    )


def _load_event_context(
    *,
    event: Event,
    person: Person,
    actor: AbstractBaseUser,
    event_type_code: str | None,
    require_archived: bool | None = False,
) -> tuple[Event, list[EventParticipant]]:
    if not isinstance(event, Event) or event.pk is None:
        raise Event.DoesNotExist
    try:
        candidate = (
            Event.objects.select_for_update()
            .select_related("event_type", "place")
            .get(pk=event.pk)
        )
    except Event.DoesNotExist:
        raise Event.DoesNotExist from None
    participants = list(
        EventParticipant.objects.select_for_update()
        .filter(event=candidate)
        .select_related("person", "role")
        .order_by("pk")
    )
    if event_type_code is None:
        if get_life_event_kind(candidate.event_type.code) is None:
            raise Event.DoesNotExist
        event_type_code = candidate.event_type.code
    _authorize_event(
        event=candidate,
        person=person,
        actor=actor,
        event_type_code=event_type_code,
        participants=participants,
        require_archived=require_archived,
    )
    return candidate, participants


def _authorize_proposed_data(
    *,
    data: EventInput,
    place: Place | None,
    actor: AbstractBaseUser,
    current_place_id: int | None = None,
) -> None:
    if not can_view_access_level(
        actor=actor,
        access_level=data.access_level,
    ):
        raise PermissionDenied(
            "K nastavení této úrovně přístupu nemáte oprávnění."
        )
    _authorize_place(
        place=place,
        actor=actor,
        hide_existence=False,
        current_place_id=current_place_id,
    )


def _duplicate_life_event_exists(
    *,
    person: Person,
    event_type_code: str,
) -> bool:
    return EventParticipant.objects.select_for_update().filter(
        person=person,
        role__code=_kind_or_error(event_type_code).role_code,
        event__event_type__code=event_type_code,
        event__deleted_at__isnull=True,
        event__archived_at__isnull=True,
    ).exists()


@transaction.atomic
def create_person_life_event(
    *,
    person: Person,
    event_type_code: str,
    data: EventInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Create one authorized life event aggregate for a person."""

    current_actor = _require_actor(actor=actor, updating=False)
    if _kind_or_error(event_type_code).shared:
        _raise_life_event_error(
            "event_type",
            "Společnou událost manželů nelze založit jen s jednou osobou.",
            "life_event_type_shared",
        )
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    event_type = _load_life_event_type(event_type_code)
    role = _load_life_event_role(event_type_code)
    if not event_type.is_active:
        _raise_life_event_error(
            "event_type",
            "Neaktivní typ nelze použít pro novou událost.",
            "life_event_type_inactive",
        )
    if event_type_code in once_per_person_role_codes() and (
        _duplicate_life_event_exists(
            person=current_person,
            event_type_code=event_type_code,
        )
    ):
        raise PermissionDenied("Událost nelze vytvořit.")
    place = _load_place(data.place)
    _authorize_proposed_data(data=data, place=place, actor=current_actor)
    current_actor = _require_actor(actor=actor, updating=False)
    return create_event(
        data=replace(data, event_type=event_type, place=place),
        participants=(
            EventParticipantInput(person=current_person, role=role),
        ),
        created_by=current_actor,
        require_complete=True,
    )


@transaction.atomic
def get_person_life_event_for_update(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
    event_type_code: str | None = None,
) -> Event:
    """Return one currently editable life event without exposing hidden state.

    Without ``event_type_code`` any supported life event type is accepted.
    """

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, _participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=event_type_code,
    )
    return candidate


@transaction.atomic
def update_person_life_event(
    *,
    person: Person,
    event: Event,
    event_type_code: str,
    data: EventInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Update one authorized life event and preserve every participant."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=event_type_code,
    )
    place = _load_place(data.place)
    _authorize_proposed_data(
        data=data,
        place=place,
        actor=current_actor,
        current_place_id=candidate.place_id,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    participant_inputs = tuple(
        EventParticipantInput(
            person=participant.person,
            role=participant.role,
            note=participant.note,
        )
        for participant in participants
    )
    return update_event(
        event=candidate,
        data=replace(
            data,
            event_type=candidate.event_type,
            place=place,
        ),
        participants=participant_inputs,
        require_complete=True,
    )


@transaction.atomic
def get_person_life_event_for_restore(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Return one archived life event the actor may currently restore."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, _participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=None,
        require_archived=True,
    )
    return candidate


@transaction.atomic
def archive_person_life_event(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Event:
    """Archive one active life event of the person (fail-closed)."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, _participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=None,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    return archive_event(
        event=candidate,
        archived_by=current_actor,
        reason=reason,
    )


@transaction.atomic
def restore_person_life_event(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Restore one archived life event of the person (fail-closed)."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, _participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=None,
        require_archived=True,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    return restore_archived_event(event=candidate)


def _require_trash_author(*, event: Event, actor: AbstractBaseUser) -> None:
    """Do koše smí jen autor události nebo admin koše (jinak 403)."""

    if not can_trash_item(actor=actor, created_by_id=event.created_by_id):
        raise PermissionDenied(
            "Událost smí smazat jen její autor nebo správce koše."
        )


@transaction.atomic
def get_person_life_event_for_trash(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Vrať aktivní nebo archivovanou událost osoby, kterou actor smí smazat."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, _participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=None,
        require_archived=None,
    )
    _require_trash_author(event=candidate, actor=current_actor)
    return candidate


@transaction.atomic
def trash_person_life_event(
    *,
    person: Person,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Event:
    """Přesuň aktivní nebo archivovanou událost osoby do osobního koše."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=current_actor)
    candidate, _participants = _load_event_context(
        event=event,
        person=current_person,
        actor=current_actor,
        event_type_code=None,
        require_archived=None,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    _require_trash_author(event=candidate, actor=current_actor)
    return trash_event(
        event=candidate,
        deleted_by=current_actor,
        reason=reason,
    )


def _load_trashed_event(
    *,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[AbstractBaseUser, Event]:
    """Vrať událost v koši, kterou actor smí spravovat, jinak selži (404).

    Koš je osobní: vlastník (``deleted_by``) a admin (``can_view_all_trash``).
    """

    current_actor = _require_actor(actor=actor, updating=True)
    if not isinstance(event, Event) or event.pk is None:
        raise Event.DoesNotExist
    try:
        candidate = (
            Event.objects.select_for_update()
            .select_related("event_type")
            .get(pk=event.pk)
        )
    except Event.DoesNotExist:
        raise Event.DoesNotExist from None
    is_admin = can_view_all_trash(actor=current_actor)
    if (
        candidate.deleted_at is None
        or get_life_event_kind(candidate.event_type.code) is None
        or not candidate.event_type.is_system
        or not (is_admin or candidate.deleted_by_id == current_actor.pk)
        or not can_view_access_level(
            actor=current_actor,
            access_level=candidate.access_level,
        )
    ):
        raise Event.DoesNotExist
    for participant in (
        EventParticipant.objects.select_for_update()
        .filter(event=candidate)
        .select_related("person")
        .order_by("pk")
    ):
        if not can_view_access_level(
            actor=current_actor,
            access_level=participant.person.access_level,
        ):
            raise Event.DoesNotExist
    return current_actor, candidate


@transaction.atomic
def get_trashed_life_event(
    *,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Vrať událost z koše pro potvrzení; cizí nebo skrytá selže jednotně."""

    return _load_trashed_event(event=event, actor=actor)[1]


@transaction.atomic
def restore_trashed_life_event(
    *,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Vrať událost z koše tam, odkud byla smazána (aktivní nebo archiv)."""

    current_actor, candidate = _load_trashed_event(event=event, actor=actor)
    _require_actor(actor=current_actor, updating=True)
    return restore_trashed_event(event=candidate)


@transaction.atomic
def purge_trashed_life_event(
    *,
    event: Event,
    actor: AbstractBaseUser | AnonymousUser,
) -> None:
    """Trvale smaž událost z koše."""

    current_actor, candidate = _load_trashed_event(event=event, actor=actor)
    _require_actor(actor=current_actor, updating=True)
    Event.objects.select_for_update().get(pk=candidate.pk)
    links = get_event_purge_links(
        actor=current_actor,
        event_ids=[candidate.pk],
        lock=True,
    )[candidate.pk]
    if links.blocked:
        raise ValidationError(PURGE_BLOCKED_MESSAGE, code="purge_blocked")
    purge_event(event=candidate)
