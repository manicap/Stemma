"""Společný lifecycle bydlišť a vazeb osoby na hrobové místo.

Služby jen mění stav pod zámkem. Oprávnění, viditelnost a kontrolu duplicit
řeší actor-aware use-cases.
"""

from typing import NoReturn, TypeVar

from django.contrib.auth.base_user import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from materials.models import ResidenceAttachment, ResidenceSource

from .models import PersonGraveSite, Residence

__all__ = (
    "archive_record",
    "purge_record",
    "restore_archived_record",
    "restore_trashed_record",
    "trash_record",
)

PersonPlaceRecord = TypeVar("PersonPlaceRecord", Residence, PersonGraveSite)

_ARCHIVE_FIELDS = (
    "archived_at",
    "archived_by",
    "archive_reason",
    "updated_at",
)
_TRASH_FIELDS = (
    "deleted_at",
    "deleted_by",
    "deletion_reason",
    "updated_at",
)


def _raise_record_error(message: str, code: str) -> NoReturn:
    raise ValidationError(message, code=code)


def _lock_record(
    record: PersonPlaceRecord,
    *,
    in_trash: bool,
) -> PersonPlaceRecord:
    model = type(record)
    locked = (
        model.objects.select_for_update()
        .filter(pk=record.pk, deleted_at__isnull=not in_trash)
        .first()
    )
    if locked is None:
        raise model.DoesNotExist
    return locked


@transaction.atomic
def archive_record(
    *,
    record: PersonPlaceRecord,
    archived_by: AbstractBaseUser | None,
    reason: str = "",
) -> PersonPlaceRecord:
    """Archivuj aktivní záznam; autor a ostatní údaje zůstanou."""

    locked = _lock_record(record, in_trash=False)
    if locked.archived_at is not None:
        _raise_record_error(
            "Archivovat lze pouze aktivní záznam.",
            "record_not_active",
        )
    locked.archived_at = timezone.now()
    locked.archived_by = archived_by
    locked.archive_reason = (reason or "").strip()
    locked.save(update_fields=_ARCHIVE_FIELDS)
    return locked


@transaction.atomic
def restore_archived_record(
    *,
    record: PersonPlaceRecord,
) -> PersonPlaceRecord:
    """Vrať archivovaný záznam mezi aktivní."""

    locked = _lock_record(record, in_trash=False)
    if locked.archived_at is None:
        _raise_record_error(
            "Obnovit lze pouze archivovaný záznam.",
            "record_not_archived",
        )
    locked.archived_at = None
    locked.archived_by = None
    locked.archive_reason = ""
    locked.save(update_fields=_ARCHIVE_FIELDS)
    return locked


@transaction.atomic
def trash_record(
    *,
    record: PersonPlaceRecord,
    deleted_by: AbstractBaseUser | None,
    reason: str = "",
) -> PersonPlaceRecord:
    """Přesuň aktivní nebo archivovaný záznam do koše.

    Stav archivace se nemění, takže obnova ho vrátí tam, odkud přišel.
    """

    locked = _lock_record(record, in_trash=False)
    locked.deleted_at = timezone.now()
    locked.deleted_by = deleted_by
    locked.deletion_reason = (reason or "").strip()
    locked.save(update_fields=_TRASH_FIELDS)
    return locked


@transaction.atomic
def restore_trashed_record(
    *,
    record: PersonPlaceRecord,
) -> PersonPlaceRecord:
    """Vrať záznam z koše do stavu před smazáním."""

    locked = _lock_record(record, in_trash=True)
    locked.deleted_at = None
    locked.deleted_by = None
    locked.deletion_reason = ""
    locked.save(update_fields=_TRASH_FIELDS)
    return locked


@transaction.atomic
def purge_record(*, record: PersonPlaceRecord) -> None:
    """Trvale smaž záznam z koše.

    U bydliště zmizí i jeho napojení na přílohy a zdroje, ty samotné
    zůstávají. Zda je actor smí odpojit, ověřuje use-case. Osoba, místo ani
    hrob se nemění.
    """

    locked = _lock_record(record, in_trash=True)
    try:
        with transaction.atomic():
            if isinstance(locked, Residence):
                ResidenceAttachment.objects.filter(residence=locked).delete()
                ResidenceSource.objects.filter(residence=locked).delete()
            locked.delete()
    except ProtectedError:
        _raise_record_error(
            "Záznam nelze trvale smazat, protože na něj vede jiný "
            "chráněný záznam.",
            "record_purge_protected",
        )
