"""Zápis společných událostí manželů (sňatek, rozvod).

Úprava, archivace, smazání a obnova používají obecné use-cases v
``use_cases.py``; zde je jen založení, protože potřebuje obě hlavní osoby.
"""

from dataclasses import replace
from typing import NoReturn

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.db import transaction

from common.permissions import can_view_access_level
from people.models import Person
from people.selectors import get_visible_people
from places.place_selectors import get_visible_access_levels

from .family_facts import SpouseFacts, get_visible_spouse_facts
from .models import Event
from .services import EventInput, EventParticipantInput, create_event
# Sdílené autorizační kroky zápisu událostí jsou interní detail aplikace.
from .use_cases import (
    _authorize_person,
    _authorize_proposed_data,
    _load_life_event_role,
    _load_life_event_type,
    _load_person,
    _load_place,
    _raise_life_event_error,
    _require_actor,
)

__all__ = (
    "create_person_divorce",
    "create_person_marriage",
    "duplicate_marriage_message",
    "get_married_people",
)

_DUPLICATE_MARRIAGE_MESSAGE = (
    "Sňatek této dvojice už je zapsaný. Chcete-li zapsat další obřad, "
    "zaškrtněte „Přesto vytvořit“."
)


def get_married_people(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[SpouseFacts, ...]:
    """Manželé z viditelných aktivních sňatků, k nimž lze zapsat rozvod."""

    return tuple(
        facts
        for facts in get_visible_spouse_facts(
            person=person,
            access_levels=get_visible_access_levels(actor),
            visible_people=get_visible_people(actor=actor),
        )
        if facts.marriages
    )


def _facts_for(
    *,
    person: Person,
    spouse: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> SpouseFacts | None:
    return next(
        (
            facts
            for facts in get_married_people(person=person, actor=actor)
            if facts.spouse.pk == spouse.pk
        ),
        None,
    )


def duplicate_marriage_message(
    *,
    person: Person,
    spouse: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> str:
    """Upozornění na už viditelný sňatek dvojice, jinak prázdný text."""

    facts = _facts_for(person=person, spouse=spouse, actor=actor)
    return _DUPLICATE_MARRIAGE_MESSAGE if facts is not None else ""


def _raise_spouse_unavailable() -> NoReturn:
    _raise_life_event_error(
        "counterpart",
        "Vybranou osobu nelze pro tuto událost použít.",
        "event_spouse_unavailable",
    )


def _load_couple(
    *,
    person: Person,
    spouse: Person | None,
    actor: AbstractBaseUser,
) -> tuple[Person, Person]:
    """Zamkni oba manžele v pořadí klíčů; skrytý selže jako neplatná volba."""

    spouse_id = spouse.pk if isinstance(spouse, Person) else None
    person_id = person.pk if isinstance(person, Person) else None
    locked = {
        item.pk: item
        for item in Person.objects.select_for_update()
        .filter(pk__in={person_id, spouse_id} - {None})
        .order_by("pk")
    }
    current_person = _load_person(person)
    _authorize_person(person=current_person, actor=actor)
    current_spouse = locked.get(spouse_id)
    if (
        current_spouse is None
        or current_spouse.pk == current_person.pk
        or current_spouse.archived_at is not None
        or current_spouse.deleted_at is not None
        or not can_view_access_level(
            actor=actor,
            access_level=current_spouse.access_level,
        )
    ):
        _raise_spouse_unavailable()
    return current_person, current_spouse


def _create_couple_event(
    *,
    event_type_code: str,
    couple: tuple[Person, Person],
    data: EventInput,
    actor: AbstractBaseUser,
) -> Event:
    event_type = _load_life_event_type(event_type_code)
    role = _load_life_event_role(event_type_code)
    if not event_type.is_active:
        _raise_life_event_error(
            "event_type",
            "Neaktivní typ nelze použít pro novou událost.",
            "life_event_type_inactive",
        )
    place = _load_place(data.place)
    _authorize_proposed_data(data=data, place=place, actor=actor)
    current_actor = _require_actor(actor=actor, updating=False)
    return create_event(
        data=replace(data, event_type=event_type, place=place),
        participants=tuple(
            EventParticipantInput(person=person, role=role)
            for person in couple
        ),
        created_by=current_actor,
        require_complete=True,
    )


@transaction.atomic
def create_person_marriage(
    *,
    person: Person,
    spouse: Person | None,
    data: EventInput,
    actor: AbstractBaseUser | AnonymousUser,
    confirm_duplicate: bool = False,
) -> Event:
    """Založ sňatek s oběma manžely; další obřad dvojice chce potvrzení."""

    current_actor = _require_actor(actor=actor, updating=False)
    couple = _load_couple(person=person, spouse=spouse, actor=current_actor)
    if not confirm_duplicate:
        message = duplicate_marriage_message(
            person=couple[0], spouse=couple[1], actor=current_actor
        )
        if message:
            _raise_life_event_error(
                "confirm_duplicate", message, "marriage_duplicate"
            )
    return _create_couple_event(
        event_type_code="marriage",
        couple=couple,
        data=data,
        actor=current_actor,
    )


@transaction.atomic
def create_person_divorce(
    *,
    person: Person,
    spouse: Person | None,
    data: EventInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> Event:
    """Založ rozvod dvojice s viditelným sňatkem, která ještě není rozvedená."""

    current_actor = _require_actor(actor=actor, updating=False)
    couple = _load_couple(person=person, spouse=spouse, actor=current_actor)
    facts = _facts_for(
        person=couple[0], spouse=couple[1], actor=current_actor
    )
    if facts is None:
        _raise_spouse_unavailable()
    if facts.is_former:
        _raise_life_event_error(
            "counterpart",
            "Tato dvojice už je rozvedená.",
            "event_couple_already_divorced",
        )
    return _create_couple_event(
        event_type_code="divorce",
        couple=couple,
        data=data,
        actor=current_actor,
    )
