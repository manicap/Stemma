"""Actor-aware hranice zápisu bydlišť osoby."""

from dataclasses import replace

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import transaction

from common.permissions import (
    can_view_access_level,
    require_active_actor_permission,
)
from materials.selectors import (
    PURGE_BLOCKED_MESSAGE,
    get_residence_purge_links,
)
from people.models import Person

from .models import Residence
from .place_selectors import RESIDENCE_CHANGE_PERMISSION
from .record_services import (
    archive_record,
    purge_record,
    restore_archived_record,
    restore_trashed_record,
    trash_record,
)
from .services import ResidenceInput, create_residence, update_residence
from .use_cases import (
    NewPlaceInput,
    authorize_access_level,
    is_accessible_place,
    load_person_for_write,
    load_trashed_record,
    require_trash_author,
    resolve_record_place,
)

__all__ = (
    "RESIDENCE_ADD_PERMISSION",
    "archive_person_residence",
    "create_person_residence",
    "get_person_residence_for_change",
    "purge_trashed_residence",
    "restore_person_residence",
    "restore_trashed_residence",
    "trash_person_residence",
    "update_person_residence",
)

RESIDENCE_ADD_PERMISSION = "places.add_residence"


def _require_actor(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    updating: bool,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=(
            RESIDENCE_CHANGE_PERMISSION
            if updating
            else RESIDENCE_ADD_PERMISSION
        ),
        denial_message="K zápisu bydlišť nemáte oprávnění.",
    )


@transaction.atomic
def create_person_residence(
    *,
    person: Person,
    data: ResidenceInput,
    actor: AbstractBaseUser | AnonymousUser,
    new_place: NewPlaceInput | None = None,
) -> Residence:
    """Vytvoř bydliště osoby, případně i s novým místem v téže transakci."""

    current_actor = _require_actor(actor=actor, updating=False)
    current_person = load_person_for_write(person=person, actor=current_actor)
    authorize_access_level(
        access_level=data.access_level,
        actor=current_actor,
    )
    place = resolve_record_place(
        place=data.place,
        new_place=new_place,
        access_level=data.access_level,
        actor=current_actor,
    )
    return create_residence(
        data=replace(data, person=current_person, place=place),
        created_by=current_actor,
    )


@transaction.atomic
def get_person_residence_for_change(
    *,
    person: Person,
    residence: Residence,
    actor: AbstractBaseUser | AnonymousUser,
    archived: bool | None = False,
) -> Residence:
    """Vrať bydliště osoby, které actor smí měnit, jinak selži jednotně.

    Bydliště s místem, které actor nevidí, se chová jako životní událost:
    nelze je měnit, takže se místo nemůže potichu ztratit. ``archived=None``
    připustí aktivní i archivovaný stav.
    """

    current_actor = _require_actor(actor=actor, updating=True)
    current_person = load_person_for_write(person=person, actor=current_actor)
    candidate = (
        Residence.objects.select_for_update()
        .select_related("residence_type", "place")
        .filter(
            pk=getattr(residence, "pk", None),
            person=current_person,
            deleted_at__isnull=True,
        )
        .first()
    )
    if (
        candidate is None
        or (
            archived is not None
            and (candidate.archived_at is not None) != archived
        )
        or not can_view_access_level(
            actor=current_actor,
            access_level=candidate.access_level,
        )
        or (
            candidate.place is not None
            and not is_accessible_place(
                place=candidate.place,
                actor=current_actor,
            )
        )
    ):
        raise Residence.DoesNotExist
    return candidate


@transaction.atomic
def update_person_residence(
    *,
    person: Person,
    residence: Residence,
    data: ResidenceInput,
    actor: AbstractBaseUser | AnonymousUser,
    new_place: NewPlaceInput | None = None,
) -> Residence:
    """Uprav aktivní bydliště; osoba ani autor se nemění."""

    candidate = get_person_residence_for_change(
        person=person,
        residence=residence,
        actor=actor,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    authorize_access_level(
        access_level=data.access_level,
        actor=current_actor,
    )
    place = resolve_record_place(
        place=data.place,
        new_place=new_place,
        access_level=data.access_level,
        actor=current_actor,
        current_place_id=candidate.place_id,
    )
    return update_residence(
        residence=candidate,
        data=replace(data, person=candidate.person, place=place),
    )


@transaction.atomic
def archive_person_residence(
    *,
    person: Person,
    record: Residence,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Residence:
    """Archivuj aktivní bydliště osoby."""

    candidate = get_person_residence_for_change(
        person=person,
        residence=record,
        actor=actor,
    )
    return archive_record(
        record=candidate,
        archived_by=_require_actor(actor=actor, updating=True),
        reason=reason,
    )


@transaction.atomic
def restore_person_residence(
    *,
    person: Person,
    record: Residence,
    actor: AbstractBaseUser | AnonymousUser,
) -> Residence:
    """Obnov archivované bydliště osoby."""

    candidate = get_person_residence_for_change(
        person=person,
        residence=record,
        actor=actor,
        archived=True,
    )
    return restore_archived_record(record=candidate)


@transaction.atomic
def trash_person_residence(
    *,
    person: Person,
    record: Residence,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Residence:
    """Přesuň aktivní nebo archivované bydliště do osobního koše."""

    candidate = get_person_residence_for_change(
        person=person,
        residence=record,
        actor=actor,
        archived=None,
    )
    current_actor = _require_actor(actor=actor, updating=True)
    require_trash_author(record=candidate, actor=current_actor)
    return trash_record(
        record=candidate,
        deleted_by=current_actor,
        reason=reason,
    )


@transaction.atomic
def restore_trashed_residence(
    *,
    record: Residence,
    actor: AbstractBaseUser | AnonymousUser,
) -> Residence:
    """Vrať bydliště z koše tam, odkud bylo smazáno."""

    current_actor = _require_actor(actor=actor, updating=True)
    return restore_trashed_record(
        record=load_trashed_record(record=record, actor=current_actor)
    )


@transaction.atomic
def purge_trashed_residence(
    *,
    record: Residence,
    actor: AbstractBaseUser | AnonymousUser,
) -> None:
    """Trvale smaž bydliště z koše a odpoj jeho přílohy a zdroje."""

    current_actor = _require_actor(actor=actor, updating=True)
    candidate = load_trashed_record(record=record, actor=current_actor)
    links = get_residence_purge_links(
        actor=current_actor,
        residence_ids=[candidate.pk],
        lock=True,
    )[candidate.pk]
    if links.blocked:
        raise ValidationError(PURGE_BLOCKED_MESSAGE, code="purge_blocked")
    purge_record(record=candidate)
