"""Společný lifecycle bydlišť a vazeb osoby na hrobové místo.

Služby jen mění stav pod zámkem. Oprávnění, viditelnost a kontrolu duplicit
řeší actor-aware use-cases.
"""

from typing import NoReturn, TypeVar

from django.contrib.auth.base_user import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import PersonGraveSite, Residence

__all__ = (
    "archive_record",
    "restore_archived_record",
)

PersonPlaceRecord = TypeVar("PersonPlaceRecord", Residence, PersonGraveSite)

_ARCHIVE_FIELDS = (
    "archived_at",
    "archived_by",
    "archive_reason",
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
