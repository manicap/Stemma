"""Actor-aware person relationship write boundary."""

from dataclasses import asdict, dataclass
from typing import NoReturn

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from common.choices import (
    AccessLevel,
    DatePrecision,
    DateQualifier,
    VerificationStatus,
)
from common.permissions import (
    can_trash_item,
    can_view_access_level,
    can_view_all_trash,
    require_active_actor_permission,
)
from materials.selectors import (
    PURGE_BLOCKED_MESSAGE,
    get_relationship_purge_links,
)

from .models import Person, PersonName, Relationship, RelationshipType
from .selectors import get_visible_relationship_overview
# Sdílený zámek zápisů vztahů je interní detail stejné aplikace.
from .services import (
    RelationshipInput,
    _lock_relationship_mutations,
    archive_relationship,
    create_relationship,
    purge_relationship,
    restore_archived_relationship,
    restore_trashed_relationship,
    trash_relationship,
    update_relationship,
    PersonNameInput,
    archive_person_name,
    create_person_name,
    restore_archived_person_name,
    update_person_name,
)

__all__ = (
    "PERSON_RELATIONSHIP_KINDS",
    "archive_alternative_name",
    "create_alternative_name",
    "get_alternative_name_for_change",
    "restore_alternative_name",
    "update_alternative_name",
    "archive_person_relationship",
    "get_person_relationship_for_restore",
    "get_person_relationship_for_trash",
    "get_trashed_relationship",
    "purge_trashed_relationship",
    "restore_person_relationship",
    "restore_trashed_person_relationship",
    "trash_person_relationship",
    "RelationshipDetailsInput",
    "PERSON_PARENT_TYPE_CODES",
    "PERSON_RELATIONSHIP_TYPE_CODES",
    "PERSON_SIBLING_TYPE_CODES",
    "get_switchable_type_codes",
    "create_person_relationship",
    "get_person_relationship_for_update",
    "update_person_relationship",
)

# Rodičovské typy, mezi kterými se smí volit i přecházet.
PERSON_PARENT_TYPE_CODES = (
    "biological_parent",
    "adoptive_parent",
    "step_parent",
    "foster_parent",
)
# Sourozenecké typy; "sibling" je biologické sourozenectví bez známých rodičů.
PERSON_SIBLING_TYPE_CODES = (
    "sibling",
    "adoptive_sibling",
    "step_sibling",
    "social_sibling",
)
# Druh akce -> povolené systémové typy; první je výchozí. Druh pojmenovává
# protistranu: "guardian" = protistrana je poručník, "ward" = svěřenec.
PERSON_RELATIONSHIP_KINDS = {
    "parent": PERSON_PARENT_TYPE_CODES,
    "child": PERSON_PARENT_TYPE_CODES,
    "partner": ("partner",),
    "guardian": ("guardian",),
    "ward": ("guardian",),
    "sibling": PERSON_SIBLING_TYPE_CODES,
    "friend": ("family_friend",),
    "other": ("other",),
}
PERSON_RELATIONSHIP_TYPE_CODES = frozenset(
    code for codes in PERSON_RELATIONSHIP_KINDS.values() for code in codes
)
def get_switchable_type_codes(code: str) -> tuple[str, ...]:
    """Typy, mezi kterými se smí uložená vazba přepnout; jinak prázdné."""

    return next(
        (
            codes
            for codes in (PERSON_PARENT_TYPE_CODES, PERSON_SIBLING_TYPE_CODES)
            if code in codes
        ),
        (),
    )


# Druhy, u kterých je protistrana v roli person_a (rodič, poručník).
_COUNTERPART_FIRST_KINDS = frozenset({"parent", "guardian"})


@dataclass(frozen=True, slots=True)
class RelationshipDetailsInput:
    """Údaje vazby upravitelné uživatelem bez typu a účastníků."""

    note: str = ""
    access_level: str = AccessLevel.PUBLIC
    verification_status: str = VerificationStatus.UNCONFIRMED
    date_precision: str = DatePrecision.UNKNOWN
    date_qualifier: str = DateQualifier.NONE
    start_year: int | None = None
    start_month: int | None = None
    start_day: int | None = None
    end_year: int | None = None
    end_month: int | None = None
    end_day: int | None = None
    original_date_text: str = ""
    date_note: str = ""


def _relationship_input(
    *,
    details: RelationshipDetailsInput,
    relationship_type: RelationshipType,
    person_a: Person,
    person_b: Person,
) -> RelationshipInput:
    return RelationshipInput(
        relationship_type=relationship_type,
        person_a=person_a,
        person_b=person_b,
        **asdict(details),
    )


def _raise_relationship_error(
    key: str,
    message: str,
    code: str,
) -> NoReturn:
    raise ValidationError({key: ValidationError(message, code=code)})


_DUPLICATE_RELATIONSHIP_MESSAGE = (
    "Stejná vazba se stejným časovým vymezením již existuje."
)


_ARCHIVED_DUPLICATE_MESSAGE = "Taková vazba existuje v archivu; obnovte ji."


def _with_readable_duplicate_error(error: ValidationError) -> ValidationError:
    """Nahraď obecnou hlášku porušeného omezení srozumitelnou zprávou."""

    if not hasattr(error, "error_dict"):
        return error
    errors = {
        field: [
            ValidationError(
                _DUPLICATE_RELATIONSHIP_MESSAGE,
                code="duplicate_relationship",
            )
            if item.code == "duplicate_relationship"
            else ValidationError(
                _ARCHIVED_DUPLICATE_MESSAGE,
                code="duplicate_archived_relationship",
            )
            if item.code == "duplicate_archived_relationship"
            else item
            for item in items
        ]
        for field, items in error.error_dict.items()
    }
    return ValidationError(errors)


def _require_actor(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    updating: bool,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=(
            "people.change_relationship"
            if updating
            else "people.add_relationship"
        ),
        denial_message="K zápisu tohoto vztahu nemáte oprávnění.",
    )


def _is_accessible_person(*, person: Person, actor: AbstractBaseUser) -> bool:
    return (
        person.archived_at is None
        and person.deleted_at is None
        and can_view_access_level(
            actor=actor,
            access_level=person.access_level,
        )
    )


def _lock_people(*people: Person) -> dict[int, Person]:
    """Zamkni předané osoby v pořadí primárních klíčů.

    Všechny zápisy vztahů jsou předem serializované společným zámkem
    ``_lock_relationship_mutations``, proto pořadí mezi jednotlivými voláními
    nemůže vést k deadlocku.
    """

    person_ids = sorted({person.pk for person in people if person.pk})
    return {
        person.pk: person
        for person in Person.objects.select_for_update()
        .filter(pk__in=person_ids)
        .order_by("pk")
    }


def _load_person(person: Person, actor: AbstractBaseUser) -> Person:
    if not isinstance(person, Person) or person.pk is None:
        raise Person.DoesNotExist
    current = _lock_people(person).get(person.pk)
    if current is None or not _is_accessible_person(
        person=current,
        actor=actor,
    ):
        raise Person.DoesNotExist
    return current


def _load_counterpart(
    *,
    counterpart: Person | None,
    person: Person,
    actor: AbstractBaseUser,
) -> Person:
    message = "Vybranou osobu nelze pro tento vztah použít."
    if (
        not isinstance(counterpart, Person)
        or counterpart.pk is None
        or counterpart.pk == person.pk
    ):
        _raise_relationship_error(
            "counterpart",
            message,
            "relationship_counterpart_unavailable",
        )
    current = _lock_people(counterpart).get(counterpart.pk)
    if current is None or not _is_accessible_person(
        person=current,
        actor=actor,
    ):
        _raise_relationship_error(
            "counterpart",
            message,
            "relationship_counterpart_unavailable",
        )
    return current


def _load_relationship_type(code: str) -> RelationshipType:
    try:
        return RelationshipType.objects.select_for_update().get(
            code=code,
            is_system=True,
        )
    except RelationshipType.DoesNotExist:
        _raise_relationship_error(
            "relationship_type",
            "Požadovaný systémový typ vazby není dostupný.",
            "relationship_type_unavailable",
        )


def _authorize_proposed_access(
    *,
    data: RelationshipDetailsInput,
    actor: AbstractBaseUser,
) -> None:
    if not can_view_access_level(actor=actor, access_level=data.access_level):
        raise PermissionDenied(
            "K nastavení této úrovně přístupu nemáte oprávnění."
        )


def _validate_type_rules(
    *,
    type_code: str,
    note: str,
    person: Person,
    counterpart: Person,
    actor: AbstractBaseUser,
    type_is_new: bool,
) -> None:
    """Pravidla jednotlivých typů nad rámec obecné služby."""

    if type_code == "other" and not note.strip():
        _raise_relationship_error(
            "note",
            "U jiné vazby napište do poznámky, co vazba znamená.",
            "relationship_note_required",
        )
    if (
        type_is_new
        and type_code == "sibling"
        and any(
            item.person.pk == counterpart.pk
            and any(
                reason.is_derived and reason.relationship_code == "biological"
                for reason in item.reasons
            )
            for item in get_visible_relationship_overview(
                person=person,
                actor=actor,
            )
        )
    ):
        _raise_relationship_error(
            "counterpart",
            "Biologické sourozenectví těchto osob už vyplývá ze společného "
            "rodiče, není potřeba ho zapisovat.",
            "relationship_sibling_already_derived",
        )


def _load_relationship_context(
    *,
    relationship: Relationship,
    person: Person,
    actor: AbstractBaseUser,
    require_archived: bool | None = False,
) -> Relationship:
    """Vrať upravitelnou vazbu, jinak jednotně selži bez prozrazení stavu.

    ``require_archived=None`` povolí aktivní i archivovanou vazbu (smazání).
    """

    if not isinstance(relationship, Relationship) or relationship.pk is None:
        raise Relationship.DoesNotExist
    try:
        candidate = (
            Relationship.objects.select_for_update()
            .select_related("relationship_type")
            .get(pk=relationship.pk)
        )
    except Relationship.DoesNotExist:
        raise Relationship.DoesNotExist from None
    if (
        candidate.deleted_at is not None
        or (
            require_archived is not None
            and (candidate.archived_at is not None) != require_archived
        )
        or person.pk not in (candidate.person_a_id, candidate.person_b_id)
        or candidate.relationship_type.code
        not in PERSON_RELATIONSHIP_TYPE_CODES
        or not candidate.relationship_type.is_system
        or not can_view_access_level(
            actor=actor,
            access_level=candidate.access_level,
        )
    ):
        raise Relationship.DoesNotExist
    people = _lock_people(
        Person(pk=candidate.person_a_id),
        Person(pk=candidate.person_b_id),
    )
    for person_id in (candidate.person_a_id, candidate.person_b_id):
        participant = people.get(person_id)
        if participant is None or not _is_accessible_person(
            person=participant,
            actor=actor,
        ):
            raise Relationship.DoesNotExist
    candidate.person_a = people[candidate.person_a_id]
    candidate.person_b = people[candidate.person_b_id]
    return candidate


@transaction.atomic
def create_person_relationship(
    *,
    person: Person,
    kind: str,
    counterpart: Person | None,
    data: RelationshipDetailsInput,
    actor: AbstractBaseUser | AnonymousUser,
    relationship_type_code: str | None = None,
) -> Relationship:
    """Vytvoř vazbu osoby jednoho z druhů ``PERSON_RELATIONSHIP_KINDS``.

    Orientaci osob určuje ``kind``; typ lze zvolit jen z jeho whitelistu.
    """

    current_actor = _require_actor(actor=actor, updating=False)
    if kind not in PERSON_RELATIONSHIP_KINDS:
        _raise_relationship_error(
            "relationship_type",
            "Toto rozhraní tento druh vazby nepodporuje.",
            "relationship_kind_unsupported",
        )
    allowed_codes = PERSON_RELATIONSHIP_KINDS[kind]
    type_code = relationship_type_code or allowed_codes[0]
    if type_code not in allowed_codes:
        _raise_relationship_error(
            "relationship_type",
            "Zvolený typ vazby pro tuto akci není povolený.",
            "relationship_type_not_allowed",
        )
    _lock_relationship_mutations()
    current_person = _load_person(person, current_actor)
    current_counterpart = _load_counterpart(
        counterpart=counterpart,
        person=current_person,
        actor=current_actor,
    )
    relationship_type = _load_relationship_type(type_code)
    _authorize_proposed_access(data=data, actor=current_actor)
    _validate_type_rules(
        type_code=type_code,
        note=data.note,
        person=current_person,
        counterpart=current_counterpart,
        actor=current_actor,
        type_is_new=True,
    )
    person_a, person_b = (
        (current_counterpart, current_person)
        if kind in _COUNTERPART_FIRST_KINDS
        else (current_person, current_counterpart)
    )
    current_actor = _require_actor(actor=actor, updating=False)
    try:
        return create_relationship(
            data=_relationship_input(
                details=data,
                relationship_type=relationship_type,
                person_a=person_a,
                person_b=person_b,
            ),
            created_by=current_actor,
        )
    except ValidationError as error:
        raise _with_readable_duplicate_error(error) from None


@transaction.atomic
def get_person_relationship_for_update(
    *,
    person: Person,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> Relationship:
    """Vrať aktuálně upravitelnou vazbu osoby bez úniku skrytého stavu."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person, current_actor)
    return _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
    )


@transaction.atomic
def update_person_relationship(
    *,
    person: Person,
    relationship: Relationship,
    data: RelationshipDetailsInput,
    actor: AbstractBaseUser | AnonymousUser,
    relationship_type_code: str | None = None,
) -> Relationship:
    """Změň údaje vazby; účastníci se nemění.

    Typ lze změnit jen v rámci rodičovských, nebo sourozeneckých typů. Duplicitu a cyklus znovu
    kontroluje ``update_relationship``.
    """

    current_actor = _require_actor(actor=actor, updating=True)
    _lock_relationship_mutations()
    current_person = _load_person(person, current_actor)
    candidate = _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
    )
    relationship_type = candidate.relationship_type
    if relationship_type_code not in (None, relationship_type.code):
        if relationship_type_code not in get_switchable_type_codes(
            relationship_type.code
        ):
            _raise_relationship_error(
                "relationship_type",
                "Typ lze změnit jen mezi rodičovskými, nebo jen mezi "
                "sourozeneckými typy.",
                "relationship_type_not_allowed",
            )
        relationship_type = _load_relationship_type(relationship_type_code)
    _authorize_proposed_access(data=data, actor=current_actor)
    _validate_type_rules(
        type_code=relationship_type.code,
        note=data.note,
        person=current_person,
        counterpart=(
            candidate.person_b
            if candidate.person_a_id == current_person.pk
            else candidate.person_a
        ),
        actor=current_actor,
        type_is_new=relationship_type.pk != candidate.relationship_type_id,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    try:
        return update_relationship(
            relationship=candidate,
            data=_relationship_input(
                details=data,
                relationship_type=relationship_type,
                person_a=candidate.person_a,
                person_b=candidate.person_b,
            ),
        )
    except ValidationError as error:
        raise _with_readable_duplicate_error(error) from None


@transaction.atomic
def get_person_relationship_for_restore(
    *,
    person: Person,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> Relationship:
    """Vrať archivovanou vazbu osoby, kterou actor smí obnovit."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person, current_actor)
    return _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
        require_archived=True,
    )


@transaction.atomic
def archive_person_relationship(
    *,
    person: Person,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Relationship:
    """Archivuj aktivní vazbu osoby; skryje se u obou osob."""

    current_actor = _require_actor(actor=actor, updating=True)
    _lock_relationship_mutations()
    current_person = _load_person(person, current_actor)
    candidate = _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    return archive_relationship(
        relationship=candidate,
        archived_by=current_actor,
        reason=reason,
    )


@transaction.atomic
def restore_person_relationship(
    *,
    person: Person,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> Relationship:
    """Obnov archivovanou vazbu; obě osoby musí být aktivní a viditelné."""

    current_actor = _require_actor(actor=actor, updating=True)
    _lock_relationship_mutations()
    current_person = _load_person(person, current_actor)
    candidate = _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
        require_archived=True,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    return restore_archived_relationship(relationship=candidate)


def _require_trash_author(
    *,
    relationship: Relationship,
    actor: AbstractBaseUser,
) -> None:
    """Do koše smí jen autor vazby nebo admin koše (jinak 403)."""

    if not can_trash_item(
        actor=actor,
        created_by_id=relationship.created_by_id,
    ):
        raise PermissionDenied(
            "Vazbu smí smazat jen její autor nebo správce koše."
        )


@transaction.atomic
def get_person_relationship_for_trash(
    *,
    person: Person,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> Relationship:
    """Vrať aktivní nebo archivovanou vazbu osoby, kterou actor smí smazat."""

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = _load_person(person, current_actor)
    candidate = _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
        require_archived=None,
    )
    _require_trash_author(relationship=candidate, actor=current_actor)
    return candidate


@transaction.atomic
def trash_person_relationship(
    *,
    person: Person,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Relationship:
    """Přesuň aktivní nebo archivovanou vazbu do osobního koše (u obou osob)."""

    current_actor = _require_actor(actor=actor, updating=True)
    _lock_relationship_mutations()
    current_person = _load_person(person, current_actor)
    candidate = _load_relationship_context(
        relationship=relationship,
        person=current_person,
        actor=current_actor,
        require_archived=None,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    _require_trash_author(relationship=candidate, actor=current_actor)
    return trash_relationship(
        relationship=candidate,
        deleted_by=current_actor,
        reason=reason,
    )


def _load_trashed_relationship(
    *,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> tuple[AbstractBaseUser, Relationship, dict[int, Person]]:
    """Vrať vazbu v koši, kterou actor smí spravovat, jinak selži (404).

    Koš je osobní: vlastník (``deleted_by``) a admin (``can_view_all_trash``).
    """

    current_actor = _require_actor(actor=actor, updating=True)
    _lock_relationship_mutations()
    if not isinstance(relationship, Relationship) or relationship.pk is None:
        raise Relationship.DoesNotExist
    try:
        candidate = (
            Relationship.objects.select_for_update()
            .select_related("relationship_type")
            .get(pk=relationship.pk)
        )
    except Relationship.DoesNotExist:
        raise Relationship.DoesNotExist from None
    is_admin = can_view_all_trash(actor=current_actor)
    if (
        candidate.deleted_at is None
        or candidate.relationship_type.code
        not in PERSON_RELATIONSHIP_TYPE_CODES
        or not candidate.relationship_type.is_system
        or not (is_admin or candidate.deleted_by_id == current_actor.pk)
        or not can_view_access_level(
            actor=current_actor,
            access_level=candidate.access_level,
        )
    ):
        raise Relationship.DoesNotExist
    people = _lock_people(
        Person(pk=candidate.person_a_id),
        Person(pk=candidate.person_b_id),
    )
    for person_id in (candidate.person_a_id, candidate.person_b_id):
        participant = people.get(person_id)
        if participant is None or not can_view_access_level(
            actor=current_actor,
            access_level=participant.access_level,
        ):
            raise Relationship.DoesNotExist
    candidate.person_a = people[candidate.person_a_id]
    candidate.person_b = people[candidate.person_b_id]
    return current_actor, candidate, people


@transaction.atomic
def get_trashed_relationship(
    *,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> Relationship:
    """Vrať vazbu z koše pro potvrzení; cizí nebo skrytá selže jednotně."""

    return _load_trashed_relationship(
        relationship=relationship,
        actor=actor,
    )[1]


@transaction.atomic
def restore_trashed_person_relationship(
    *,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> Relationship:
    """Vrať vazbu z koše tam, odkud byla smazána (aktivní nebo archiv)."""

    current_actor, candidate, people = _load_trashed_relationship(
        relationship=relationship,
        actor=actor,
    )
    if candidate.archived_at is None and not all(
        _is_accessible_person(person=person, actor=current_actor)
        for person in people.values()
    ):
        _raise_relationship_error(
            "relationship",
            "Vazbu nelze obnovit, protože některá z osob je archivovaná "
            "nebo smazaná.",
            "relationship_restore_person_inactive",
        )
    _require_actor(actor=current_actor, updating=True)
    return restore_trashed_relationship(relationship=candidate)


@transaction.atomic
def purge_trashed_relationship(
    *,
    relationship: Relationship,
    actor: AbstractBaseUser | AnonymousUser,
) -> None:
    """Trvale smaž vazbu z koše."""

    current_actor, candidate, _people = _load_trashed_relationship(
        relationship=relationship,
        actor=actor,
    )
    _require_actor(actor=current_actor, updating=True)
    Relationship.objects.select_for_update().get(pk=candidate.pk)
    links = get_relationship_purge_links(
        actor=current_actor,
        relationship_ids=[candidate.pk],
        lock=True,
    )[candidate.pk]
    if links.blocked:
        raise ValidationError(PURGE_BLOCKED_MESSAGE, code="purge_blocked")
    purge_relationship(relationship=candidate)


# --- Alternativní jména osoby ----------------------------------------------


def _require_name_actor(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    updating: bool,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=(
            "people.change_personname" if updating else "people.add_personname"
        ),
        denial_message="K zápisu jmen osoby nemáte oprávnění.",
    )


def _load_name_person(person: Person, actor: AbstractBaseUser) -> Person:
    if not isinstance(person, Person) or person.pk is None:
        raise Person.DoesNotExist
    current = Person.objects.select_for_update().filter(pk=person.pk).first()
    if current is None or not _is_accessible_person(
        person=current,
        actor=actor,
    ):
        raise Person.DoesNotExist
    return current


def _load_alternative_name(
    *,
    person_name: PersonName,
    person: Person,
    actor: AbstractBaseUser,
    archived: bool,
) -> PersonName:
    """Skryté, cizí nebo jinak neplatné jméno se chová jako neexistující."""

    candidate = (
        PersonName.objects.select_for_update()
        .select_related("name_type")
        .filter(pk=getattr(person_name, "pk", None), person_id=person.pk)
        .first()
    )
    if (
        candidate is None
        or candidate.deleted_at is not None
        or (candidate.archived_at is not None) != archived
        or not can_view_access_level(
            actor=actor,
            access_level=candidate.access_level,
        )
    ):
        raise PersonName.DoesNotExist
    return candidate


def _authorize_name_access(*, data: PersonNameInput, actor) -> None:
    if not can_view_access_level(actor=actor, access_level=data.access_level):
        raise PermissionDenied(
            "K nastavení této úrovně přístupu nemáte oprávnění."
        )


@transaction.atomic
def create_alternative_name(
    *,
    person: Person,
    data: PersonNameInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonName:
    """Přidej osobě alternativní jméno (fail-closed)."""

    current_actor = _require_name_actor(actor=actor, updating=False)
    current_person = _load_name_person(person, current_actor)
    _authorize_name_access(data=data, actor=current_actor)
    return create_person_name(
        person=current_person,
        data=data,
        created_by=current_actor,
    )


@transaction.atomic
def get_alternative_name_for_change(
    *,
    person: Person,
    person_name: PersonName,
    actor: AbstractBaseUser | AnonymousUser,
    archived: bool = False,
) -> PersonName:
    """Vrať jméno osoby, které actor smí upravit, archivovat či obnovit."""

    current_actor = _require_name_actor(actor=actor, updating=True)
    current_person = _load_name_person(person, current_actor)
    return _load_alternative_name(
        person_name=person_name,
        person=current_person,
        actor=current_actor,
        archived=archived,
    )


@transaction.atomic
def update_alternative_name(
    *,
    person: Person,
    person_name: PersonName,
    data: PersonNameInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonName:
    """Uprav aktivní alternativní jméno osoby."""

    candidate = get_alternative_name_for_change(
        person=person,
        person_name=person_name,
        actor=actor,
    )
    _authorize_name_access(
        data=data,
        actor=_require_name_actor(actor=actor, updating=True),
    )
    return update_person_name(person_name=candidate, data=data)


@transaction.atomic
def archive_alternative_name(
    *,
    person: Person,
    person_name: PersonName,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> PersonName:
    """Archivuj aktivní alternativní jméno osoby."""

    candidate = get_alternative_name_for_change(
        person=person,
        person_name=person_name,
        actor=actor,
    )
    return archive_person_name(
        person_name=candidate,
        archived_by=_require_name_actor(actor=actor, updating=True),
        reason=reason,
    )


@transaction.atomic
def restore_alternative_name(
    *,
    person: Person,
    person_name: PersonName,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonName:
    """Obnov archivované alternativní jméno osoby."""

    candidate = get_alternative_name_for_change(
        person=person,
        person_name=person_name,
        actor=actor,
        archived=True,
    )
    return restore_archived_person_name(person_name=candidate)
