"""Popisky událostí na kartě osoby, v detailu, archivu a PDF.

Jména pocházejí jen z osob viditelných pro actora; skrytá hlavní osoba se
vynechá beze stopy.
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser

from common.date_text import format_partial_date, partial_date_value
from events.life_events import get_life_event_kind, principal_role_code
from events.models import Event, EventParticipant

from .models import Person
from .selectors import get_visible_people

__all__ = ("annotate_event_labels", "event_year_text")


def event_year_text(event: Event) -> str:
    """Rok události („1950“, „asi 1950“), není-li znám, prázdný text."""

    return format_partial_date(
        replace(
            partial_date_value(event),
            start_month=None,
            start_day=None,
            end_month=None,
            end_day=None,
        )
    )


def _join_names(names: list[str]) -> str:
    """„A“, „A a B“, „A, B a C“."""

    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} a {names[-1]}"


def _person_name(person: Person, suffixes: Mapping[int, str]) -> str:
    name = " ".join(
        part.strip()
        for part in (person.first_name, person.last_name)
        if part and part.strip()
    )
    return f"{name or 'Osoba'}{suffixes.get(person.pk, '')}"


def annotate_event_labels(
    events: Iterable[Event],
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    suffixes: Mapping[int, str],
) -> None:
    """Doplň událostem popisky z pohledu ``person`` jedním dotazem.

    ``card_title`` je celý nadpis („Sňatek · Jan Novák“, „Svědek · Sňatek:
    Jan Novák a Anna Nováková“). ``shared_with`` jsou jména ostatních
    viditelných hlavních osob, je-li ``person`` také hlavní osobou.
    ``companions`` jsou ostatní viditelní účastníci i s rolí.
    """

    events = list(events)
    participants: dict[int, list[EventParticipant]] = {}
    for participant in EventParticipant.objects.filter(
        event_id__in=[event.pk for event in events],
        person__in=get_visible_people(actor=actor).values("pk"),
    ).select_related("person", "role"):
        participants.setdefault(participant.event_id, []).append(participant)

    for event in events:
        base = event.title or event.event_type.name
        principal_code = principal_role_code(event.event_type.code)
        own_roles: list[str] = []
        others: list[str] = []
        companions: list[str] = []
        is_principal = False
        for participant in participants.get(event.pk, ()):
            principal = participant.role.code == principal_code
            if participant.person_id == person.pk:
                is_principal = is_principal or principal
                own_roles.append(participant.role.name)
            elif principal:
                others.append(_person_name(participant.person, suffixes))
            else:
                companions.append(
                    f"{participant.role.name}:"
                    f" {_person_name(participant.person, suffixes)}"
                )
        names = _join_names(others)
        event.shared_with = names if is_principal else ""
        event.companions = companions
        kind = get_life_event_kind(event.event_type.code)
        if own_roles and not is_principal:
            event.card_title = f"{', '.join(own_roles)} · {base}"
            if names:
                event.card_title += f": {names}"
        elif kind is not None and kind.shared and names:
            event.card_title = f"{base} · {names}"
        else:
            event.card_title = base
