"""Doménové služby aplikace people."""

from dataclasses import dataclass
from typing import NoReturn

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.core.exceptions import NON_FIELD_ERRORS, PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from common.choices import (
    AccessLevel,
    DatePrecision,
    DateQualifier,
    Gender,
    VerificationStatus,
)
from common.permissions import can_view_access_level
from materials.models import RelationshipAttachment, RelationshipSource

from .models import (
    NameType,
    Person,
    PersonCategory,
    PersonName,
    Relationship,
    RelationshipType,
)
from .search_selectors import normalize_person_search_text

__all__ = (
    "BasicPersonInput",
    "PersonInput",
    "PersonNameInput",
    "RelationshipInput",
    "archive_person_name",
    "archive_relationship",
    "create_person",
    "create_person_name",
    "create_relationship",
    "purge_relationship",
    "restore_archived_person_name",
    "restore_archived_relationship",
    "restore_trashed_relationship",
    "trash_relationship",
    "update_person",
    "update_person_basic",
    "update_person_name",
    "update_relationship",
)

_PARENT_RELATIONSHIP_TYPE_CODES = frozenset(
    {
        "biological_parent",
        "adoptive_parent",
        "step_parent",
        "foster_parent",
    }
)


@dataclass(frozen=True, slots=True)
class BasicPersonInput:
    """Úplný snapshot údajů zpřístupněných základním formulářem."""

    category: PersonCategory | None = None
    gender: str = Gender.UNKNOWN
    first_name: str = ""
    last_name: str = ""
    notes: str = ""


@dataclass(frozen=True, slots=True)
class PersonInput:
    """Úplný vstup základních editovatelných údajů osoby."""

    category: PersonCategory | None = None
    gender: str = Gender.UNKNOWN
    first_name: str = ""
    last_name: str = ""
    title_before_name: str = ""
    title_after_name: str = ""
    notes: str = ""
    biography: str = ""
    access_level: str = AccessLevel.PUBLIC
    verification_status: str = VerificationStatus.UNCONFIRMED


@dataclass(frozen=True, slots=True)
class RelationshipInput:
    """Hodnoty pro vytvoření nebo změnu vazby mezi osobami."""

    relationship_type: RelationshipType
    person_a: Person
    person_b: Person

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


def _raise_service_error(key: str, message: str, code: str) -> NoReturn:
    raise ValidationError(
        {key: ValidationError(message, code=code)}
    )


def _load_person_category(
    category: PersonCategory | None,
) -> PersonCategory | None:
    if category is None:
        return None
    if category.pk is None:
        _raise_service_error(
            "category",
            "Kategorie osoby musí být uložená v databázi.",
            "person_category_unsaved",
        )
    try:
        return PersonCategory.objects.get(pk=category.pk)
    except PersonCategory.DoesNotExist:
        _raise_service_error(
            "category",
            "Kategorie osoby musí být uložená v databázi.",
            "person_category_unsaved",
        )


def _load_person_created_by(
    created_by: AbstractBaseUser | None,
) -> AbstractBaseUser | None:
    if created_by is None:
        return None
    if created_by.pk is None:
        _raise_service_error(
            "created_by",
            "Autor musí být uložený v databázi.",
            "person_created_by_unsaved",
        )
    user_model = get_user_model()
    try:
        return user_model._default_manager.get(pk=created_by.pk)
    except user_model.DoesNotExist:
        _raise_service_error(
            "created_by",
            "Autor musí být uložený v databázi.",
            "person_created_by_unsaved",
        )


def create_person(
    *,
    data: PersonInput,
    created_by: AbstractBaseUser | None = None,
) -> Person:
    """Atomicky vytvoř osobu přes validační doménovou hranici."""

    with transaction.atomic():
        person = Person(
            category=_load_person_category(data.category),
            gender=data.gender,
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            title_before_name=data.title_before_name.strip(),
            title_after_name=data.title_after_name.strip(),
            notes=data.notes.strip(),
            biography=data.biography.strip(),
            access_level=data.access_level,
            verification_status=data.verification_status,
            created_by=_load_person_created_by(created_by),
        )
        person.full_clean()
        person.save()
        return Person.objects.select_related("category", "created_by").get(
            pk=person.pk
        )


def update_person(
    *,
    person: Person,
    data: PersonInput,
    actor: AbstractBaseUser,
) -> Person:
    """Atomicky a autorizovaně změň základní údaje osoby."""

    with transaction.atomic():
        current = _load_person_for_update(
            person=person,
            actor=actor,
        )
        _apply_basic_person_input(current=current, data=data)
        current.title_before_name = data.title_before_name.strip()
        current.title_after_name = data.title_after_name.strip()
        current.biography = data.biography.strip()
        return _validate_save_and_reload_person(current)


def update_person_basic(
    *,
    person: Person,
    data: BasicPersonInput,
    actor: AbstractBaseUser,
) -> Person:
    """Změň jen pole v základním formuláři a ostatní zachovej z DB."""

    with transaction.atomic():
        current = _load_person_for_update(
            person=person,
            actor=actor,
        )
        _apply_basic_person_input(current=current, data=data)
        return _validate_save_and_reload_person(current)


def _load_person_for_update(
    *,
    person: Person,
    actor: AbstractBaseUser,
) -> Person:
    """Ověř actora a vrať čerstvou uzamčenou editovatelnou osobu."""

    if person.pk is None:
        _raise_service_error(
            "person",
            "Osoba musí být uložená v databázi.",
            "person_unsaved",
        )

    user_model = get_user_model()
    if not getattr(actor, "is_authenticated", False) or actor.pk is None:
        raise PermissionDenied("K úpravě osoby nemáte oprávnění.")
    try:
        current_actor = user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist as exc:
        raise PermissionDenied(
            "K úpravě osoby nemáte oprávnění."
        ) from exc
    if (
        not current_actor.is_active
        or not current_actor.has_perm("people.change_person")
    ):
        raise PermissionDenied("K úpravě osoby nemáte oprávnění.")

    try:
        current = Person.objects.select_for_update().get(pk=person.pk)
    except Person.DoesNotExist:
        _raise_service_error(
            "person",
            "Osoba musí být uložená v databázi.",
            "person_unsaved",
        )
    if (
        current.archived_at is not None
        or current.deleted_at is not None
        or not can_view_access_level(
            actor=current_actor,
            access_level=current.access_level,
        )
    ):
        raise Person.DoesNotExist
    return current


def _apply_basic_person_input(
    *,
    current: Person,
    data: BasicPersonInput | PersonInput,
) -> None:
    current.category = _load_person_category(data.category)
    current.gender = data.gender
    current.first_name = data.first_name.strip()
    current.last_name = data.last_name.strip()
    current.notes = data.notes.strip()


def _validate_save_and_reload_person(current: Person) -> Person:
    current.full_clean()
    current.save()
    return Person.objects.select_related("category", "created_by").get(
        pk=current.pk
    )


def _load_relationship_type(
    relationship_type: RelationshipType,
) -> RelationshipType:
    if relationship_type.pk is None:
        _raise_service_error(
            "relationship_type",
            "Typ vazby musí být uložený v databázi.",
            "relationship_type_unsaved",
        )

    try:
        return RelationshipType.objects.select_for_update().get(
            pk=relationship_type.pk
        )
    except RelationshipType.DoesNotExist:
        _raise_service_error(
            "relationship_type",
            "Typ vazby musí být uložený v databázi.",
            "relationship_type_unsaved",
        )


def _lock_relationship_mutations() -> None:
    """Serializuj vztahové zápisy společným prvním řádkovým zámkem."""

    sentinel_ids = list(
        RelationshipType.objects.select_for_update()
        .filter(
            code__in=_PARENT_RELATIONSHIP_TYPE_CODES,
            is_system=True,
        )
        .order_by("pk")
        .values_list("pk", flat=True)[:1]
    )
    if not sentinel_ids:
        _raise_service_error(
            "relationship_type",
            "Chybí systémová konfigurace pro bezpečný zápis vazby.",
            "relationship_configuration_invalid",
        )


def _load_relationship_people(
    person_a: Person,
    person_b: Person,
) -> tuple[Person, Person]:
    """Načti a zamkni obě osoby vždy ve stejném pořadí primárních klíčů."""

    specifications = (
        (
            "person_a",
            "relationship_person_a_unsaved",
            person_a,
        ),
        (
            "person_b",
            "relationship_person_b_unsaved",
            person_b,
        ),
    )
    if person_a.pk is None:
        _raise_service_error(
            "person_a",
            "Osoba musí být uložená v databázi.",
            "relationship_person_a_unsaved",
        )

    person_ids = sorted(
        {
            person.pk
            for person in (person_a, person_b)
            if person.pk is not None
        }
    )
    people_by_id = {
        person.pk: person
        for person in Person.objects.select_for_update()
        .filter(pk__in=person_ids)
        .order_by("pk")
    }
    for key, code, person in specifications:
        if person.pk is None or person.pk not in people_by_id:
            _raise_service_error(
                key,
                "Osoba musí být uložená v databázi.",
                code,
            )

    return people_by_id[person_a.pk], people_by_id[person_b.pk]


def _load_created_by(
    created_by: AbstractBaseUser | None,
) -> AbstractBaseUser | None:
    if created_by is None:
        return None
    if created_by.pk is None:
        _raise_service_error(
            "created_by",
            "Autor musí být uložený v databázi.",
            "relationship_created_by_unsaved",
        )

    user_model = get_user_model()
    try:
        return user_model._default_manager.select_for_update().get(
            pk=created_by.pk
        )
    except user_model.DoesNotExist:
        _raise_service_error(
            "created_by",
            "Autor musí být uložený v databázi.",
            "relationship_created_by_unsaved",
        )


def _normalize_people(
    relationship_type: RelationshipType,
    person_a: Person,
    person_b: Person,
) -> tuple[Person, Person]:
    if (
        relationship_type.is_symmetric
        and person_a.pk != person_b.pk
        and person_a.pk > person_b.pk
    ):
        return person_b, person_a
    return person_a, person_b


def _validate_parent_relationship_cycle(
    *,
    relationship_type: RelationshipType,
    person_a: Person,
    person_b: Person,
    exclude_relationship_id: int | None = None,
) -> None:
    if (
        relationship_type.code not in _PARENT_RELATIONSHIP_TYPE_CODES
        or person_a.pk == person_b.pk
    ):
        return

    relationships = Relationship.objects.select_for_update().filter(
        deleted_at__isnull=True,
        archived_at__isnull=True,
        relationship_type__code__in=_PARENT_RELATIONSHIP_TYPE_CODES,
    )
    if exclude_relationship_id is not None:
        relationships = relationships.exclude(pk=exclude_relationship_id)

    adjacency: dict[int, set[int]] = {}
    for parent_id, child_id in relationships.values_list(
        "person_a_id",
        "person_b_id",
    ):
        adjacency.setdefault(parent_id, set()).add(child_id)

    target_id = person_a.pk
    pending = [person_b.pk]
    visited: set[int] = set()

    while pending:
        current_id = pending.pop()
        if current_id == target_id:
            raise ValidationError(
                {
                    "person_b": ValidationError(
                        "Tato rodičovská vazba by vytvořila cyklus.",
                        code="relationship_parent_cycle",
                        params={
                            "person_a_id": person_a.pk,
                            "person_b_id": person_b.pk,
                            "relationship_type_id": relationship_type.pk,
                            "relationship_type_code": (
                                relationship_type.code
                            ),
                        },
                    )
                }
            )
        if current_id in visited:
            continue
        visited.add(current_id)
        pending.extend(adjacency.get(current_id, ()))


def _apply_input(
    relationship: Relationship,
    *,
    data: RelationshipInput,
    relationship_type: RelationshipType,
    person_a: Person,
    person_b: Person,
) -> None:
    relationship.relationship_type = relationship_type
    relationship.person_a = person_a
    relationship.person_b = person_b
    relationship.note = data.note
    relationship.access_level = data.access_level
    relationship.verification_status = data.verification_status
    relationship.date_precision = data.date_precision
    relationship.date_qualifier = data.date_qualifier
    relationship.start_year = data.start_year
    relationship.start_month = data.start_month
    relationship.start_day = data.start_day
    relationship.end_year = data.end_year
    relationship.end_month = data.end_month
    relationship.end_day = data.end_day
    relationship.original_date_text = data.original_date_text
    relationship.date_note = data.date_note


def _reload_relationship(relationship_id: int) -> Relationship:
    return Relationship.objects.select_related(
        "relationship_type",
        "person_a",
        "person_b",
        "created_by",
    ).get(pk=relationship_id)


def _has_duplicate_relationship(
    relationship: Relationship,
    *,
    exclude_pk: int | None,
    archived: bool | None = None,
) -> bool:
    filters: dict[str, object] = {
        "relationship_type_id": relationship.relationship_type_id,
        "person_a_id": relationship.person_a_id,
        "person_b_id": relationship.person_b_id,
        "deleted_at__isnull": True,
        "date_precision": relationship.date_precision,
    }
    if relationship.date_precision != DatePrecision.UNKNOWN:
        filters.update(
            sort_date=relationship.sort_date,
            sort_date_end=relationship.sort_date_end,
        )

    if archived is not None:
        filters["archived_at__isnull"] = not archived
    queryset = Relationship.objects.filter(**filters)
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)
    return queryset.exists()


def _raise_duplicate_relationship() -> NoReturn:
    _raise_service_error(
        NON_FIELD_ERRORS,
        "Stejná vazba se stejným časovým vymezením již existuje.",
        "duplicate_relationship",
    )


def _raise_duplicate_for(
    candidate: Relationship,
    *,
    exclude_pk: int | None,
) -> None:
    """Rozliš aktivní duplicitu od vazby, která existuje jen v archivu."""

    if _has_duplicate_relationship(
        candidate,
        exclude_pk=exclude_pk,
        archived=False,
    ):
        _raise_duplicate_relationship()
    if _has_duplicate_relationship(
        candidate,
        exclude_pk=exclude_pk,
        archived=True,
    ):
        _raise_service_error(
            NON_FIELD_ERRORS,
            "Taková vazba existuje v archivu; obnovte ji.",
            "duplicate_archived_relationship",
        )


def _full_clean_relationship(
    candidate: Relationship,
    *,
    exclude_pk: int | None,
) -> None:
    try:
        candidate.full_clean()
    except ValidationError as error:
        items = [
            item
            for group in getattr(error, "error_dict", {}).values()
            for item in group
        ] + list(getattr(error, "error_list", []))
        if any(item.code == "duplicate_relationship" for item in items):
            _raise_duplicate_for(candidate, exclude_pk=exclude_pk)
        raise


def create_relationship(
    *,
    data: RelationshipInput,
    created_by: AbstractBaseUser | None = None,
) -> Relationship:
    """Atomicky vytvoř a vrať čerstvě načtenou vazbu."""

    candidate: Relationship | None = None
    try:
        with transaction.atomic():
            _lock_relationship_mutations()
            relationship_type = _load_relationship_type(
                data.relationship_type
            )
            person_a, person_b = _load_relationship_people(
                data.person_a,
                data.person_b,
            )
            current_created_by = _load_created_by(created_by)

            if not relationship_type.is_active:
                _raise_service_error(
                    "relationship_type",
                    "Neaktivní typ vazby nelze použít pro nový vztah.",
                    "relationship_type_inactive",
                )

            person_a, person_b = _normalize_people(
                relationship_type,
                person_a,
                person_b,
            )
            _validate_parent_relationship_cycle(
                relationship_type=relationship_type,
                person_a=person_a,
                person_b=person_b,
            )
            candidate = Relationship(created_by=current_created_by)
            _apply_input(
                candidate,
                data=data,
                relationship_type=relationship_type,
                person_a=person_a,
                person_b=person_b,
            )
            _full_clean_relationship(candidate, exclude_pk=None)
            candidate.save()
            return _reload_relationship(candidate.pk)
    except IntegrityError:
        if candidate is not None:
            _raise_duplicate_for(candidate, exclude_pk=None)
        raise


def update_relationship(
    *,
    relationship: Relationship,
    data: RelationshipInput,
) -> Relationship:
    """Atomicky změň a vrať čerstvě načtenou vazbu."""

    if relationship.pk is None:
        _raise_service_error(
            "relationship",
            "Vazba musí být uložená v databázi.",
            "relationship_unsaved",
        )

    candidate: Relationship | None = None
    relationship_id = relationship.pk
    try:
        with transaction.atomic():
            _lock_relationship_mutations()
            try:
                candidate = Relationship.objects.select_for_update().get(
                    pk=relationship_id
                )
            except Relationship.DoesNotExist:
                _raise_service_error(
                    "relationship",
                    "Vazba musí být uložená v databázi.",
                    "relationship_unsaved",
                )

            if candidate.deleted_at is not None:
                _raise_service_error(
                    "relationship",
                    "Měkce odstraněnou vazbu nelze upravit.",
                    "relationship_deleted",
                )

            original_relationship_type_id = candidate.relationship_type_id
            relationship_type = _load_relationship_type(
                data.relationship_type
            )
            person_a, person_b = _load_relationship_people(
                data.person_a,
                data.person_b,
            )

            if (
                not relationship_type.is_active
                and relationship_type.pk != original_relationship_type_id
            ):
                _raise_service_error(
                    "relationship_type",
                    "Na jiný neaktivní typ vazby nelze přejít.",
                    "relationship_type_inactive",
                )

            person_a, person_b = _normalize_people(
                relationship_type,
                person_a,
                person_b,
            )
            _validate_parent_relationship_cycle(
                relationship_type=relationship_type,
                person_a=person_a,
                person_b=person_b,
                exclude_relationship_id=relationship_id,
            )
            _apply_input(
                candidate,
                data=data,
                relationship_type=relationship_type,
                person_a=person_a,
                person_b=person_b,
            )
            _full_clean_relationship(candidate, exclude_pk=relationship_id)
            candidate.save()
            return _reload_relationship(candidate.pk)
    except IntegrityError:
        if candidate is not None:
            _raise_duplicate_for(candidate, exclude_pk=relationship_id)
        raise


def _lock_lifecycle_relationship(relationship: Relationship) -> Relationship:
    if not isinstance(relationship, Relationship) or relationship.pk is None:
        _raise_service_error(
            "relationship",
            "Vazba musí být uložená v databázi.",
            "relationship_unsaved",
        )
    _lock_relationship_mutations()
    try:
        locked = (
            Relationship.objects.select_for_update()
            .select_related("relationship_type")
            .get(pk=relationship.pk)
        )
    except Relationship.DoesNotExist:
        _raise_service_error(
            "relationship",
            "Vazba musí být uložená v databázi.",
            "relationship_unsaved",
        )
    if locked.deleted_at is not None:
        _raise_service_error(
            "relationship",
            "Měkce odstraněnou vazbu nelze archivovat ani obnovit.",
            "relationship_deleted",
        )
    return locked


@transaction.atomic
def archive_relationship(
    *,
    relationship: Relationship,
    archived_by: AbstractBaseUser | None,
    reason: str = "",
) -> Relationship:
    """Archivuj aktivní vazbu jako celek (skryje ji u obou osob)."""

    locked = _lock_lifecycle_relationship(relationship)
    _load_relationship_people(
        Person(pk=locked.person_a_id),
        Person(pk=locked.person_b_id),
    )
    if locked.archived_at is not None:
        _raise_service_error(
            "relationship",
            "Archivovat lze pouze aktivní vazbu.",
            "relationship_not_active",
        )
    locked.archived_at = timezone.now()
    locked.archived_by = archived_by
    locked.archive_reason = (reason or "").strip()
    locked.save(
        update_fields=(
            "archived_at",
            "archived_by",
            "archive_reason",
            "updated_at",
        )
    )
    return _reload_relationship(locked.pk)


@transaction.atomic
def restore_archived_relationship(*, relationship: Relationship) -> Relationship:
    """Obnov archivovanou vazbu, pokud nevznikne duplicita ani cyklus."""

    locked = _lock_lifecycle_relationship(relationship)
    person_a, person_b = _load_relationship_people(
        Person(pk=locked.person_a_id),
        Person(pk=locked.person_b_id),
    )
    if locked.archived_at is None:
        _raise_service_error(
            "relationship",
            "Obnovit lze pouze archivovanou vazbu.",
            "relationship_not_archived",
        )
    if _has_duplicate_relationship(
        locked,
        exclude_pk=locked.pk,
        archived=False,
    ):
        _raise_service_error(
            "relationship",
            "Vazbu nelze obnovit, protože stejná aktivní vazba už existuje.",
            "relationship_restore_duplicate",
        )
    # Archivované hrany se do kontroly cyklu nepočítají, proto se cyklus
    # kontroluje proti aktivním hranám až při obnově.
    try:
        _validate_parent_relationship_cycle(
            relationship_type=locked.relationship_type,
            person_a=person_a,
            person_b=person_b,
            exclude_relationship_id=locked.pk,
        )
    except ValidationError:
        _raise_service_error(
            "relationship",
            "Obnova by vytvořila cyklus v rodičovských vazbách; nejdřív "
            "archivujte konfliktní vazbu.",
            "relationship_restore_parent_cycle",
        )
    locked.archived_at = None
    locked.archived_by = None
    locked.archive_reason = ""
    locked.save(
        update_fields=(
            "archived_at",
            "archived_by",
            "archive_reason",
            "updated_at",
        )
    )
    return _reload_relationship(locked.pk)


def _lock_trash_relationship(
    relationship: Relationship,
    *,
    in_trash: bool,
) -> Relationship:
    if not isinstance(relationship, Relationship) or relationship.pk is None:
        _raise_service_error(
            "relationship",
            "Vazba musí být uložená v databázi.",
            "relationship_unsaved",
        )
    _lock_relationship_mutations()
    try:
        locked = (
            Relationship.objects.select_for_update()
            .select_related("relationship_type")
            .get(pk=relationship.pk)
        )
    except Relationship.DoesNotExist:
        _raise_service_error(
            "relationship",
            "Vazba musí být uložená v databázi.",
            "relationship_unsaved",
        )
    if (locked.deleted_at is not None) != in_trash:
        _raise_service_error(
            "relationship",
            "Vazba už je v koši." if not in_trash else "Vazba není v koši.",
            (
                "relationship_already_in_trash"
                if not in_trash
                else "relationship_not_in_trash"
            ),
        )
    return locked


@transaction.atomic
def trash_relationship(
    *,
    relationship: Relationship,
    deleted_by: AbstractBaseUser | None,
    reason: str = "",
) -> Relationship:
    """Přesuň aktivní nebo archivovanou vazbu do koše (soft-delete).

    Stav archivace se nemění, takže obnova z koše vrátí vazbu tam, odkud
    přišla. Vazba zmizí u obou osob; ``deleted_by`` určuje, čí osobní koš ji
    obsahuje.
    """

    locked = _lock_trash_relationship(relationship, in_trash=False)
    _load_relationship_people(
        Person(pk=locked.person_a_id),
        Person(pk=locked.person_b_id),
    )
    locked.deleted_at = timezone.now()
    locked.deleted_by = deleted_by
    locked.deletion_reason = (reason or "").strip()
    locked.save(
        update_fields=(
            "deleted_at",
            "deleted_by",
            "deletion_reason",
            "updated_at",
        )
    )
    return _reload_relationship(locked.pk)


@transaction.atomic
def restore_trashed_relationship(
    *,
    relationship: Relationship,
) -> Relationship:
    """Vrať vazbu z koše do stavu před smazáním (aktivní nebo archiv).

    Obnova nesmí vytvořit duplicitu s aktivní ani archivovanou vazbou
    (databázová unikátnost je počítá obě); u aktivní vazby se navíc znovu
    kontroluje cyklus rodičů.
    """

    locked = _lock_trash_relationship(relationship, in_trash=True)
    person_a, person_b = _load_relationship_people(
        Person(pk=locked.person_a_id),
        Person(pk=locked.person_b_id),
    )
    if _has_duplicate_relationship(locked, exclude_pk=locked.pk):
        _raise_service_error(
            "relationship",
            "Vazbu nelze obnovit, protože stejná vazba už existuje "
            "(aktivní nebo v archivu).",
            "relationship_restore_duplicate",
        )
    if locked.archived_at is None:
        try:
            _validate_parent_relationship_cycle(
                relationship_type=locked.relationship_type,
                person_a=person_a,
                person_b=person_b,
                exclude_relationship_id=locked.pk,
            )
        except ValidationError:
            _raise_service_error(
                "relationship",
                "Obnova by vytvořila cyklus v rodičovských vazbách; nejdřív "
                "archivujte konfliktní vazbu.",
                "relationship_restore_parent_cycle",
            )
    locked.deleted_at = None
    locked.deleted_by = None
    locked.deletion_reason = ""
    try:
        with transaction.atomic():
            locked.save(
                update_fields=(
                    "deleted_at",
                    "deleted_by",
                    "deletion_reason",
                    "updated_at",
                )
            )
    except IntegrityError:
        _raise_service_error(
            "relationship",
            "Vazbu nelze obnovit, protože stejná vazba už existuje "
            "(aktivní nebo v archivu).",
            "relationship_restore_duplicate",
        )
    return _reload_relationship(locked.pk)


@transaction.atomic
def purge_relationship(*, relationship: Relationship) -> None:
    """Trvale smaž vazbu z koše.

    Spolu s ní zmizí všechna její napojení na přílohy a zdroje; samotné
    přílohy a zdroje zůstávají. Zda actor napojení smí odstranit, ověřuje
    use-case.
    """

    locked = _lock_trash_relationship(relationship, in_trash=True)
    try:
        with transaction.atomic():
            RelationshipAttachment.objects.filter(
                relationship_id=locked.pk
            ).delete()
            RelationshipSource.objects.filter(relationship_id=locked.pk).delete()
            locked.delete()
    except ProtectedError:
        _raise_service_error(
            "relationship",
            "Vazbu nelze trvale smazat, protože na ni vede jiný "
            "chráněný záznam.",
            "relationship_purge_protected",
        )


# --- Alternativní jména osoby ----------------------------------------------

_PERSON_NAME_FIELDS = (
    "value",
    "note",
    "access_level",
    "verification_status",
    "date_precision",
    "date_qualifier",
    "start_year",
    "start_month",
    "start_day",
    "end_year",
    "end_month",
    "end_day",
    "original_date_text",
    "date_note",
)


@dataclass(frozen=True, slots=True)
class PersonNameInput:
    """Údaje alternativního jména; osoba a normalizace sem nepatří."""

    name_type: NameType
    value: str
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


def _load_name_type(name_type: NameType, *, current: int | None) -> NameType:
    try:
        loaded = NameType.objects.get(pk=getattr(name_type, "pk", None))
    except (NameType.DoesNotExist, TypeError, ValueError):
        loaded = None
    # Neaktivní typ smí zůstat jen u jména, které ho už má.
    if loaded is None or (not loaded.is_active and loaded.pk != current):
        _raise_service_error(
            "name_type",
            "Vyberte platný typ jména.",
            "person_name_type_invalid",
        )
    return loaded


def _apply_person_name_input(
    candidate: PersonName,
    *,
    data: PersonNameInput,
) -> None:
    value = " ".join(str(data.value or "").split())
    if not value:
        _raise_service_error(
            "value",
            "Jméno je povinné.",
            "person_name_value_required",
        )
    candidate.name_type = _load_name_type(
        data.name_type,
        current=candidate.name_type_id,
    )
    for field in _PERSON_NAME_FIELDS:
        setattr(candidate, field, getattr(data, field))
    candidate.value = value
    candidate.note = str(data.note or "").strip()
    # Normalizace vzniká vždy na serveru, nikdy z formuláře.
    candidate.normalized_value = normalize_person_search_text(value)
    candidate.full_clean()


def _lock_person_name(person_name: PersonName) -> PersonName:
    if not isinstance(person_name, PersonName) or person_name.pk is None:
        raise PersonName.DoesNotExist
    locked = (
        PersonName.objects.select_for_update()
        .filter(pk=person_name.pk)
        .first()
    )
    if locked is None or locked.deleted_at is not None:
        raise PersonName.DoesNotExist
    return locked


def _reload_person_name(pk: int) -> PersonName:
    return PersonName.objects.select_related("name_type").get(pk=pk)


@transaction.atomic
def create_person_name(
    *,
    person: Person,
    data: PersonNameInput,
    created_by: AbstractBaseUser | None = None,
) -> PersonName:
    """Vytvoř alternativní jméno osoby."""

    try:
        current_person = Person.objects.select_for_update().get(
            pk=getattr(person, "pk", None)
        )
    except (Person.DoesNotExist, TypeError, ValueError):
        raise Person.DoesNotExist from None
    candidate = PersonName(person=current_person, created_by=created_by)
    _apply_person_name_input(candidate, data=data)
    candidate.save()
    return _reload_person_name(candidate.pk)


@transaction.atomic
def update_person_name(
    *,
    person_name: PersonName,
    data: PersonNameInput,
) -> PersonName:
    """Změň aktivní alternativní jméno; osoba ani autor se nemění."""

    locked = _lock_person_name(person_name)
    if locked.archived_at is not None:
        _raise_service_error(
            "person_name",
            "Archivované jméno nelze upravit.",
            "person_name_archived",
        )
    _apply_person_name_input(locked, data=data)
    locked.save()
    return _reload_person_name(locked.pk)


@transaction.atomic
def archive_person_name(
    *,
    person_name: PersonName,
    archived_by: AbstractBaseUser | None,
    reason: str = "",
) -> PersonName:
    """Archivuj aktivní alternativní jméno."""

    locked = _lock_person_name(person_name)
    if locked.archived_at is not None:
        _raise_service_error(
            "person_name",
            "Archivovat lze pouze aktivní jméno.",
            "person_name_not_active",
        )
    locked.archived_at = timezone.now()
    locked.archived_by = archived_by
    locked.archive_reason = str(reason or "").strip()
    locked.save(
        update_fields=(
            "archived_at",
            "archived_by",
            "archive_reason",
            "updated_at",
        )
    )
    return _reload_person_name(locked.pk)


@transaction.atomic
def restore_archived_person_name(*, person_name: PersonName) -> PersonName:
    """Vrať archivované alternativní jméno mezi aktivní."""

    locked = _lock_person_name(person_name)
    if locked.archived_at is None:
        _raise_service_error(
            "person_name",
            "Obnovit lze pouze archivované jméno.",
            "person_name_not_archived",
        )
    locked.archived_at = None
    locked.archived_by = None
    locked.archive_reason = ""
    locked.save(
        update_fields=(
            "archived_at",
            "archived_by",
            "archive_reason",
            "updated_at",
        )
    )
    return _reload_person_name(locked.pk)
