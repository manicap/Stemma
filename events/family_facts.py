"""Rodinné skutečnosti odvozené z viditelných událostí (manželství, kmotrovství).

Modul závisí jen na modelech, aby ho mohly používat selectory ``people`` i
use-cases ``events``. Vstupem jsou výhradně aktivní události, jejichž úroveň
přístupu je mezi předanými ``access_levels``, a osoby z předaného querysetu;
obojí určuje actor-aware volající, takže nic skrytého se do výsledku nedostane.
"""

from collections.abc import Collection
from dataclasses import dataclass

from django.db.models import Q, QuerySet

from common.choices import DateQualifier
from common.ordering import partial_date_ordering
from people.models import Person

from .models import Event, EventParticipant

__all__ = (
    "GodparentFacts",
    "SpouseFacts",
    "get_visible_godparent_facts",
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
    access_levels: Collection[str],
    event_type_codes: tuple[str, ...],
    role_codes: tuple[str, ...],
) -> dict[int, Event]:
    return {
        event.pk: event
        for event in Event.objects.filter(
            participants__person_id=person.pk,
            participants__role__code__in=role_codes,
            event_type__code__in=event_type_codes,
            event_type__is_system=True,
            access_level__in=access_levels,
            archived_at__isnull=True,
            deleted_at__isnull=True,
        )
        .select_related("event_type")
        .distinct()
    }


def get_visible_spouse_facts(
    *,
    person: Person,
    access_levels: Collection[str],
    visible_people: QuerySet[Person],
) -> tuple[SpouseFacts, ...]:
    """Vrať manžele osoby z viditelných sňatků a rozvodů (dva dotazy).

    Zahrnuje i dvojici, u níž je vidět jen rozvod; tu volající rozezná podle
    prázdných ``marriages``. Volající odpovídá za viditelnost ``person``.
    """

    events = _visible_family_events(
        person=person,
        access_levels=access_levels,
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
        .order_by("person_id", *partial_date_ordering("event__"), "event_id")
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


@dataclass(frozen=True, slots=True)
class GodparentFacts:
    """Kmotr nebo kmotřenec osoby a křty, ze kterých to vyplývá."""

    counterpart: Person
    counterpart_is_godparent: bool
    baptisms: tuple[Event, ...]


def get_visible_godparent_facts(
    *,
    person: Person,
    access_levels: Collection[str],
    visible_people: QuerySet[Person],
) -> tuple[GodparentFacts, ...]:
    """Vrať viditelné kmotry a kmotřence osoby z křtů (dva dotazy)."""

    events = _visible_family_events(
        person=person,
        access_levels=access_levels,
        event_type_codes=("baptism",),
        role_codes=("baptized_person", "godparent"),
    )
    if not events:
        return ()
    own_roles: dict[int, set[str]] = {}
    others: list[EventParticipant] = []
    for participant in (
        EventParticipant.objects.filter(
            Q(person_id=person.pk)
            | Q(person__in=visible_people.order_by().values("pk")),
            event_id__in=events,
            role__code__in=("baptized_person", "godparent"),
        )
        .select_related("person", "role")
        .order_by("person_id", *partial_date_ordering("event__"), "event_id")
    ):
        if participant.person_id == person.pk:
            own_roles.setdefault(participant.event_id, set()).add(
                participant.role.code
            )
        else:
            others.append(participant)
    people: dict[int, Person] = {}
    grouped: dict[tuple[int, bool], list[Event]] = {}
    for participant in others:
        is_godparent = participant.role.code == "godparent"
        needed = "baptized_person" if is_godparent else "godparent"
        if needed not in own_roles.get(participant.event_id, ()):
            continue
        people[participant.person_id] = participant.person
        grouped.setdefault((participant.person_id, is_godparent), []).append(
            events[participant.event_id]
        )
    return tuple(
        GodparentFacts(
            counterpart=people[person_id],
            counterpart_is_godparent=is_godparent,
            baptisms=tuple(items),
        )
        for (person_id, is_godparent), items in grouped.items()
    )
