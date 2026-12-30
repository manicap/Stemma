"""Doménové služby katalogu míst."""

from dataclasses import dataclass
from decimal import Decimal
from typing import NoReturn

from django.contrib.auth.base_user import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from common.choices import AccessLevel, VerificationStatus
from people.search_selectors import normalize_person_search_text

from .models import Place, PlaceType

__all__ = (
    "PlaceInput",
    "archive_place",
    "create_place",
    "restore_archived_place",
    "update_place",
)


@dataclass(frozen=True, slots=True)
class PlaceInput:
    """Úplný snapshot editovatelných údajů jednoho místa.

    ``normalized_name`` mezi vstupy nepatří, počítá ho vždy služba.
    """

    name: str
    place_type: PlaceType | None = None
    parent: Place | None = None
    country: str = ""
    description: str = ""
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    coordinate_precision_m: int | None = None
    access_level: str = AccessLevel.PUBLIC
    verification_status: str = VerificationStatus.UNCONFIRMED


def _raise_service_error(key: str, message: str, code: str) -> NoReturn:
    raise ValidationError({key: ValidationError(message, code=code)})


def _lock_place_mutations() -> None:
    """Serializuj zápisy míst společným prvním řádkovým zámkem.

    Bez něj by dvě souběžné změny nadřazeného místa mohly vytvořit cyklus,
    který by žádná z nich sama neviděla.
    """

    sentinel_ids = list(
        PlaceType.objects.select_for_update()
        .filter(is_system=True)
        .order_by("pk")
        .values_list("pk", flat=True)[:1]
    )
    if not sentinel_ids:
        _raise_service_error(
            "place_type",
            "Chybí systémová konfigurace pro bezpečný zápis místa.",
            "place_configuration_invalid",
        )


def _load_place_type(
    place_type: PlaceType | None,
    *,
    current_id: int | None,
) -> PlaceType | None:
    if place_type is None:
        return None
    loaded = PlaceType.objects.filter(pk=place_type.pk).first()
    # Neaktivní typ smí zůstat jen u místa, které ho už má.
    if loaded is None or (not loaded.is_active and loaded.pk != current_id):
        _raise_service_error(
            "place_type",
            "Vyberte platný typ místa.",
            "place_type_invalid",
        )
    return loaded


def _load_parent_place(parent: Place | None) -> Place | None:
    if parent is None:
        return None
    loaded = (
        Place.objects.select_for_update().filter(pk=parent.pk).first()
        if parent.pk is not None
        else None
    )
    if loaded is None:
        _raise_service_error(
            "parent",
            "Nadřazené místo musí být uložené v databázi.",
            "place_parent_unsaved",
        )
    return loaded


def _apply_place_input(candidate: Place, *, data: PlaceInput) -> None:
    name = " ".join(str(data.name or "").split())
    if not name:
        _raise_service_error(
            "name",
            "Název místa je povinný.",
            "place_name_required",
        )
    candidate.place_type = _load_place_type(
        data.place_type,
        current_id=candidate.place_type_id,
    )
    candidate.parent = _load_parent_place(data.parent)
    candidate.name = name
    candidate.normalized_name = normalize_person_search_text(name)
    candidate.country = data.country.strip()
    candidate.description = data.description.strip()
    candidate.latitude = data.latitude
    candidate.longitude = data.longitude
    candidate.coordinate_precision_m = data.coordinate_precision_m
    candidate.access_level = data.access_level
    candidate.verification_status = data.verification_status
    try:
        candidate.full_clean()
    except ValidationError as error:
        errors = dict(error.error_dict)
        # Technické pole formulář nezná; chyba patří k názvu.
        normalized_errors = errors.pop("normalized_name", None)
        if normalized_errors and "name" not in errors:
            errors["name"] = [
                ValidationError(
                    "Zadejte platný a dostatečně krátký název místa.",
                    code="place_name_invalid",
                )
            ]
        raise ValidationError(errors) from None


def _lock_place(place: Place) -> Place:
    locked = (
        Place.objects.select_for_update()
        .filter(pk=getattr(place, "pk", None), deleted_at__isnull=True)
        .first()
    )
    if locked is None:
        raise Place.DoesNotExist
    return locked


def _reload_place(place_id: int) -> Place:
    return Place.objects.select_related("place_type", "parent").get(
        pk=place_id
    )


@transaction.atomic
def create_place(
    *,
    data: PlaceInput,
    created_by: AbstractBaseUser | None = None,
) -> Place:
    """Vytvoř místo; normalizovaný název počítá server."""

    _lock_place_mutations()
    candidate = Place(created_by=created_by)
    _apply_place_input(candidate, data=data)
    candidate.save()
    return _reload_place(candidate.pk)


@transaction.atomic
def update_place(*, place: Place, data: PlaceInput) -> Place:
    """Změň aktivní místo; cyklus hierarchie se kontroluje pod zámkem."""

    _lock_place_mutations()
    locked = _lock_place(place)
    if locked.archived_at is not None:
        _raise_service_error(
            "place",
            "Archivované místo nelze upravit.",
            "place_archived",
        )
    _apply_place_input(locked, data=data)
    locked.save()
    return _reload_place(locked.pk)


_ARCHIVE_FIELDS = (
    "archived_at",
    "archived_by",
    "archive_reason",
    "updated_at",
)


@transaction.atomic
def archive_place(
    *,
    place: Place,
    archived_by: AbstractBaseUser | None,
    reason: str = "",
) -> Place:
    """Archivuj aktivní místo; záznamy, které ho používají, se nemění."""

    locked = _lock_place(place)
    if locked.archived_at is not None:
        _raise_service_error(
            "place",
            "Archivovat lze pouze aktivní místo.",
            "place_not_active",
        )
    locked.archived_at = timezone.now()
    locked.archived_by = archived_by
    locked.archive_reason = (reason or "").strip()
    locked.save(update_fields=_ARCHIVE_FIELDS)
    return _reload_place(locked.pk)


@transaction.atomic
def restore_archived_place(*, place: Place) -> Place:
    """Vrať archivované místo mezi aktivní."""

    locked = _lock_place(place)
    if locked.archived_at is None:
        _raise_service_error(
            "place",
            "Obnovit lze pouze archivované místo.",
            "place_not_archived",
        )
    locked.archived_at = None
    locked.archived_by = None
    locked.archive_reason = ""
    locked.save(update_fields=_ARCHIVE_FIELDS)
    return _reload_place(locked.pk)
