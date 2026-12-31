"""Rodinné skutečnosti odvozené z viditelných událostí (manželství).

Modul závisí jen na modelech, aby ho mohly používat selectory ``people`` i
use-cases ``events``. Vstupem jsou výhradně aktivní události, jejichž úroveň
přístupu actor vidí, a osoby z předaného querysetu; nic skrytého se do
výsledku nedostane ani nepřímo.
"""

from dataclasses import dataclass

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.db.models import QuerySet

from common.choices import AccessLevel, DateQualifier
from common.permissions import can_view_access_level
from people.models import Person

from .models import Event, EventParticipant

__all__ = (
    "SpouseFacts",
    "get_visible_spouse_facts",
)


@dataclass(frozen=True, slots=True)
class SpouseFacts:
    """Viditelné sňatky a rozvody jedné dvojice."""

    spouse: Person
    marriages: tuple[Event, ...]
    divorces: tuple[Event, ...]

    @property
    def is_former(self) -> bool:
        """Existuje rozvod, po kterém prokazatelně nenásleduje sňatek."""

        return bool(self.divorces) and not any(
            all(
                _is_provably_after(marriage, divorce)
                for divorce in self.divorces
            )
            for marriage in self.marriages
        )


def _has_certain_date(event: Event) -> bool:
    return (
        event.date_qualifier == DateQualifier.NONE
        and event.sort_date is not None
        and event.sort_date_end is not None
    )


def _is_provably_after(later: Event, earlier: Event) -> bool:
    """Nejisté nebo neznámé datum se za důkaz pořadí nepovažuje."""

    return (
        _has_certain_date(later)
        and _has_certain_date(earlier)
        and later.sort_date > earlier.sort_date_end
    )


def _visible_family_events(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    event_type_codes: tuple[str, ...],
    role_codes: tuple[str, ...],
) -> dict[int, Event]:
    levels = [
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=level)
    ]
    return {
        event.pk: event
        for event in Event.objects.filter(
            participants__person_id=person.pk,
            participants__role__code__in=role_codes,
            event_type__code__in=event_type_codes,
            event_type__is_system=True,
            access_level__in=levels,
            archived_at__isnull=True,
            deleted_at__isnull=True,
        )
        .select_related("event_type")
        .distinct()
    }


def get_visible_spouse_facts(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    visible_people: QuerySet[Person],
) -> tuple[SpouseFacts, ...]:
    """Vrať manžele osoby z viditelných sňatků a rozvodů (dva dotazy).

    Zahrnuje i dvojici, u níž je vidět jen rozvod; tu volající rozezná podle
    prázdných ``marriages``. Volající odpovídá za viditelnost ``person``.
    """

    events = _visible_family_events(
        person=person,
        actor=actor,
        event_type_codes=("marriage", "divorce"),
        role_codes=("spouse",),
    )
    if not events:
        return ()
    spouses: dict[int, Person] = {}
    grouped: dict[int, dict[str, list[Event]]] = {}
    for participant in (
        EventParticipant.objects.filter(
            event_id__in=events,
            role__code="spouse",
            person__in=visible_people.order_by().values("pk"),
        )
        .exclude(person_id=person.pk)
        .select_related("person")
        .order_by("person_id", "event__sort_date", "event_id")
    ):
        event = events[participant.event_id]
        spouses[participant.person_id] = participant.person
        grouped.setdefault(
            participant.person_id, {"marriage": [], "divorce": []}
        )[event.event_type.code].append(event)
    return tuple(
        SpouseFacts(
            spouse=spouses[spouse_id],
            marriages=tuple(items["marriage"]),
            divorces=tuple(items["divorce"]),
        )
        for spouse_id, items in grouped.items()
    )
