"""Rychlé přidání nové osoby rovnou s vazbou na prohlíženou osobu.

Osoba, vazby a vyplněné události vzniknou v jedné transakci přes stávající
hranice zápisu. Selže-li kterákoli část, neuloží se nic.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import TypeVar

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import transaction

from common.choices import DatePrecision
from common.partial_dates import PartialDateValue
from common.permissions import require_active_actor_permission
from events.marriage_use_cases import create_person_marriage
from events.models import EventType
from events.services import EventInput
from events.use_cases import create_person_life_event
from places.models import Place
from places.use_cases import (
    NewPlaceInput,
    authorize_access_level,
    resolve_record_place,
)

from .models import NameType, Person, Relationship
from .search_selectors import normalize_person_search_text
from .selectors import get_visible_people, get_visible_relationship_overview
from .services import PersonInput, PersonNameInput, create_person
from .use_cases import (
    RelationshipDetailsInput,
    create_alternative_name,
    create_person_relationship,
)

__all__ = (
    "BIRTH_NAME_CODE",
    "FAMILY_KINDS",
    "NewRelativeInput",
    "create_relative",
    "find_visible_namesakes",
    "get_visible_biological_parents",
    "get_visible_partners",
)

FAMILY_KINDS = ("mother", "father", "child", "spouse", "sibling")
BIRTH_NAME_CODE = "birth_name"
_BIOLOGICAL_PARENT = "biological_parent"
_POSSIBLE_MATCH_MESSAGE = (
    "Osoba tohoto jména už je v evidenci. Vyberte ji, nebo zaškrtněte "
    "„Přesto vytvořit“."
)
_DATE_PARTS = frozenset(PartialDateValue.__slots__)
_Result = TypeVar("_Result")


@dataclass(frozen=True, slots=True)
class NewRelativeInput:
    """Nová osoba a údaje, které se s ní mají uložit najednou.

    ``other_parent`` platí jen pro dítě, ``shared_parents`` pro sourozence
    a ``marriage_date`` pro manžela nebo manželku.
    """

    person: PersonInput
    birth_surname: str = ""
    birth_date: PartialDateValue | None = None
    birth_place: Place | None = None
    new_birth_place: NewPlaceInput | None = None
    death_date: PartialDateValue | None = None
    marriage_date: PartialDateValue | None = None
    other_parent: Person | None = None
    shared_parents: tuple[Person, ...] = ()
    confirm_match: bool = False


def _has_date(date: PartialDateValue | None) -> bool:
    return date is not None and (
        date.date_precision != DatePrecision.UNKNOWN
    )


def _usable(person: Person) -> bool:
    return person.archived_at is None and person.deleted_at is None


def get_visible_partners(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[Person, ...]:
    """Viditelní partneři a manželé, které lze zapsat jako druhého rodiče."""

    return tuple(
        item.person
        for item in get_visible_relationship_overview(
            person=person, actor=actor
        )
        if _usable(item.person)
        and any(reason.category == "partner" for reason in item.reasons)
    )


def get_visible_biological_parents(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[Person, ...]:
    """Viditelní biologičtí rodiče; skrytý rodič se chová jako nezapsaný."""

    overview = get_visible_relationship_overview(person=person, actor=actor)
    relationship_ids = {
        item.person.pk: [
            relationship_id
            for reason in item.reasons
            if reason.relationship_code == _BIOLOGICAL_PARENT
            for relationship_id in reason.relationship_ids
        ]
        for item in overview
        if _usable(item.person)
    }
    # Stejný typ vazby spojuje osobu i s jejími dětmi; rodič je person_a.
    parent_ids = set(
        Relationship.objects.filter(
            pk__in=[pk for ids in relationship_ids.values() for pk in ids],
            person_b=person,
        ).values_list("person_a_id", flat=True)
    )
    return tuple(
        item.person for item in overview if item.person.pk in parent_ids
    )


def find_visible_namesakes(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    first_name: str,
    last_name: str,
    exclude: Person | None = None,
) -> tuple[Person, ...]:
    """Viditelné osoby stejného jména a příjmení bez ohledu na diakritiku.

    Shodu se skrytou osobou výsledek nijak nenaznačí.
    """

    wanted = (
        normalize_person_search_text(first_name),
        normalize_person_search_text(last_name),
    )
    if not any(wanted):
        return ()
    return tuple(
        person
        for person in get_visible_people(actor=actor)
        if _usable(person)
        and person.pk != getattr(exclude, "pk", None)
        and (
            normalize_person_search_text(person.first_name),
            normalize_person_search_text(person.last_name),
        )
        == wanted
    )


def _under(
    call: Callable[[], _Result],
    *,
    date_field: str | None = None,
    **fields: str | None,
) -> _Result:
    """Spusť dílčí zápis a jeho chyby přiřaď polím společného formuláře."""

    try:
        return call()
    except ValidationError as error:
        if not hasattr(error, "error_dict"):
            raise
        errors: dict[str, list[ValidationError]] = {}
        for name, items in error.error_dict.items():
            target = date_field if name in _DATE_PARTS else fields.get(name)
            errors.setdefault(target or "__all__", []).extend(items)
        raise ValidationError(errors) from None


def _event_input(
    *,
    code: str,
    access_level: str,
    date: PartialDateValue | None,
    place: Place | None = None,
) -> EventInput:
    event_type = EventType.objects.get(code=code, is_system=True)
    return EventInput(
        event_type=event_type,
        place=place,
        access_level=access_level,
        **(asdict(date) if _has_date(date) else {}),
    )


def _require(actor, permission: str) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=permission,
        denial_message="K přidání nové osoby nemáte oprávnění.",
    )


def _selected(
    chosen: tuple[Person, ...],
    available: tuple[Person, ...],
    field: str,
) -> tuple[Person, ...]:
    ids = {person.pk for person in chosen}
    result = tuple(person for person in available if person.pk in ids)
    if len(result) != len(ids):
        raise ValidationError(
            {
                field: ValidationError(
                    "Vybranou osobu nelze použít.",
                    code="relative_unavailable",
                )
            }
        )
    return result


def _link(
    *,
    person: Person,
    kind: str,
    counterpart: Person,
    actor: AbstractBaseUser,
    access_level: str,
    field: str | None = None,
) -> None:
    _under(
        lambda: create_person_relationship(
            person=person,
            kind=kind,
            counterpart=counterpart,
            data=RelationshipDetailsInput(access_level=access_level),
            actor=actor,
        ),
        counterpart=field,
        person_a=field,
        person_b=field,
    )


@transaction.atomic
def create_relative(
    *,
    person: Person,
    kind: str,
    data: NewRelativeInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> Person:
    """Založ matku, otce, dítě, manžela nebo sourozence jako novou osobu.

    Vazby, události, další jméno i nové místo přebírají úroveň přístupu nové
    osoby, aby o ní neprozradily víc než ona sama.
    """

    if kind not in FAMILY_KINDS:
        raise ValueError(f"Nepodporovaný druh příbuzného: {kind}")
    current_actor = _require(actor, "people.add_person")
    if kind != "spouse":
        _require(actor, "people.add_relationship")
    current = get_visible_people(actor=current_actor).filter(
        pk=person.pk, archived_at=None, deleted_at=None
    ).first()
    if current is None:
        raise Person.DoesNotExist
    access_level = data.person.access_level
    authorize_access_level(access_level=access_level, actor=current_actor)

    other_parents: tuple[Person, ...] = ()
    if kind == "child" and data.other_parent is not None:
        other_parents = _selected(
            (data.other_parent,),
            get_visible_partners(person=current, actor=current_actor),
            "other_parent",
        )
    shared_parents: tuple[Person, ...] = ()
    if kind == "sibling":
        available = get_visible_biological_parents(
            person=current, actor=current_actor
        )
        shared_parents = _selected(
            data.shared_parents, available, "shared_parents"
        )
        if available and not shared_parents:
            raise ValidationError(
                {
                    "shared_parents": ValidationError(
                        "Vyberte alespoň jednoho společného rodiče.",
                        code="shared_parent_required",
                    )
                }
            )

    if not data.confirm_match and find_visible_namesakes(
        actor=current_actor,
        first_name=data.person.first_name,
        last_name=data.person.last_name,
        exclude=current,
    ):
        raise ValidationError(
            {
                "confirm_match": ValidationError(
                    _POSSIBLE_MATCH_MESSAGE, code="person_possible_match"
                )
            }
        )

    relative = create_person(data=data.person, created_by=current_actor)
    if data.birth_surname.strip():
        name_type = NameType.objects.filter(
            code=BIRTH_NAME_CODE, is_active=True
        ).first()
        if name_type is None:
            raise ValidationError(
                {"birth_surname": "Rodné příjmení teď nelze uložit."}
            )
        _under(
            lambda: create_alternative_name(
                person=relative,
                data=PersonNameInput(
                    name_type=name_type,
                    value=data.birth_surname,
                    access_level=access_level,
                ),
                actor=current_actor,
            ),
            value="birth_surname",
        )

    if _has_date(data.birth_date) or data.birth_place or data.new_birth_place:
        _require(actor, "events.add_event")
        birth_place = resolve_record_place(
            place=data.birth_place,
            new_place=data.new_birth_place,
            access_level=access_level,
            actor=current_actor,
        )
        _under(
            lambda: create_person_life_event(
                person=relative,
                event_type_code="birth",
                data=_event_input(
                    code="birth",
                    access_level=access_level,
                    date=data.birth_date,
                    place=birth_place,
                ),
                actor=current_actor,
            ),
            date_field="birth_date",
            place="place",
        )
    if _has_date(data.death_date):
        _under(
            lambda: create_person_life_event(
                person=relative,
                event_type_code="death",
                data=_event_input(
                    code="death",
                    access_level=access_level,
                    date=data.death_date,
                ),
                actor=current_actor,
            ),
            date_field="death_date",
        )

    if kind in ("mother", "father"):
        _link(
            person=current,
            kind="parent",
            counterpart=relative,
            actor=current_actor,
            access_level=access_level,
        )
    elif kind == "child":
        _link(
            person=relative,
            kind="parent",
            counterpart=current,
            actor=current_actor,
            access_level=access_level,
        )
        for parent in other_parents:
            _link(
                person=relative,
                kind="parent",
                counterpart=parent,
                actor=current_actor,
                access_level=access_level,
                field="other_parent",
            )
    elif kind == "spouse":
        _under(
            lambda: create_person_marriage(
                person=current,
                spouse=relative,
                data=_event_input(
                    code="marriage",
                    access_level=access_level,
                    date=data.marriage_date,
                ),
                actor=current_actor,
            ),
            date_field="marriage_date",
        )
    elif shared_parents:
        for parent in shared_parents:
            _link(
                person=relative,
                kind="parent",
                counterpart=parent,
                actor=current_actor,
                access_level=access_level,
                field="shared_parents",
            )
    else:
        _link(
            person=current,
            kind="sibling",
            counterpart=relative,
            actor=current_actor,
            access_level=access_level,
        )
    return relative
