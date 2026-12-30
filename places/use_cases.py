"""Actor-aware hranice zápisu míst."""

from dataclasses import replace

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from common.permissions import (
    can_view_access_level,
    require_active_actor_permission,
)

from .models import Place
from .place_selectors import PLACE_CHANGE_PERMISSION, find_visible_places_by_name
from .place_services import (
    PlaceInput,
    archive_place,
    create_place,
    restore_archived_place,
    update_place,
)

__all__ = (
    "PLACE_ADD_PERMISSION",
    "archive_visible_place",
    "authorize_selected_place",
    "create_visible_place",
    "duplicate_place_message",
    "get_place_for_change",
    "restore_visible_place",
    "update_visible_place",
)

PLACE_ADD_PERMISSION = "places.add_place"
_DUPLICATE_NAMES_LIMIT = 5


def _require_actor(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    updating: bool,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=(
            PLACE_CHANGE_PERMISSION if updating else PLACE_ADD_PERMISSION
        ),
        denial_message="K zápisu míst nemáte oprávnění.",
    )


def _is_accessible(*, place: Place, actor: AbstractBaseUser) -> bool:
    return place.deleted_at is None and can_view_access_level(
        actor=actor,
        access_level=place.access_level,
    )


def authorize_selected_place(
    *,
    place: Place | None,
    actor: AbstractBaseUser,
    current_place_id: int | None = None,
) -> Place | None:
    """Ověř pod zámkem místo zvolené do záznamu a vrať jeho čerstvý stav.

    Archivované místo projde jen tehdy, když ho záznam už má.
    """

    if place is None:
        return None
    loaded = (
        Place.objects.select_for_update()
        .filter(pk=getattr(place, "pk", None))
        .first()
    )
    if (
        loaded is None
        or not _is_accessible(place=loaded, actor=actor)
        or (loaded.archived_at is not None and loaded.pk != current_place_id)
    ):
        raise PermissionDenied("K použití tohoto místa nemáte oprávnění.")
    return loaded


def duplicate_place_message(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    name: str,
) -> str:
    """Upozornění na viditelná místa stejného názvu; jinak prázdný text."""

    places = list(
        find_visible_places_by_name(actor=actor, name=name)[
            :_DUPLICATE_NAMES_LIMIT
        ]
    )
    if not places:
        return ""
    labels = []
    for place in places:
        details = [
            detail
            for detail in (
                place.place_type.name if place.place_type else "",
                place.presentation_parent_name or "",
                "archivované" if place.archived_at else "",
            )
            if detail
        ]
        labels.append(
            f"{place.name} ({', '.join(details)})" if details else place.name
        )
    return (
        f"Místo s tímto názvem už existuje: {'; '.join(labels)}. "
        "Chcete-li založit další, zaškrtněte „Přesto vytvořit“."
    )


def _authorize_access_level(*, data: PlaceInput, actor) -> None:
    if not can_view_access_level(actor=actor, access_level=data.access_level):
        raise PermissionDenied(
            "K nastavení této úrovně přístupu nemáte oprávnění."
        )


@transaction.atomic
def create_visible_place(
    *,
    data: PlaceInput,
    actor: AbstractBaseUser | AnonymousUser,
    confirm_duplicate: bool = False,
) -> Place:
    """Vytvoř místo; shodný název vyžaduje výslovné potvrzení."""

    current_actor = _require_actor(actor=actor, updating=False)
    _authorize_access_level(data=data, actor=current_actor)
    parent = authorize_selected_place(place=data.parent, actor=current_actor)
    if not confirm_duplicate:
        message = duplicate_place_message(actor=current_actor, name=data.name)
        if message:
            raise ValidationError(
                {
                    "confirm_duplicate": ValidationError(
                        message,
                        code="place_duplicate",
                    )
                }
            )
    return create_place(
        data=replace(data, parent=parent),
        created_by=current_actor,
    )


@transaction.atomic
def get_place_for_change(
    *,
    place: Place,
    actor: AbstractBaseUser | AnonymousUser,
    archived: bool = False,
) -> Place:
    """Vrať místo, které actor smí upravit, archivovat, případně obnovit."""

    current_actor = _require_actor(actor=actor, updating=True)
    loaded = (
        Place.objects.select_for_update()
        .select_related("place_type")
        .filter(pk=getattr(place, "pk", None))
        .first()
    )
    if (
        loaded is None
        or not _is_accessible(place=loaded, actor=current_actor)
        or (loaded.archived_at is not None) != archived
    ):
        raise Place.DoesNotExist
    return loaded


@transaction.atomic
def update_visible_place(
    *,
    place: Place,
    data: PlaceInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> Place:
    """Uprav aktivní místo.

    Nadřazené místo, které actor nevidí, formulář nezobrazuje. Odeslání bez
    volby ho proto zachová, aby se vazba neztratila potichu.
    """

    candidate = get_place_for_change(place=place, actor=actor)
    current_actor = _require_actor(actor=actor, updating=True)
    _authorize_access_level(data=data, actor=current_actor)
    parent = authorize_selected_place(
        place=data.parent,
        actor=current_actor,
        current_place_id=candidate.parent_id,
    )
    if (
        parent is None
        and candidate.parent is not None
        and not _is_accessible(place=candidate.parent, actor=current_actor)
    ):
        parent = candidate.parent
    return update_place(place=candidate, data=replace(data, parent=parent))


@transaction.atomic
def archive_visible_place(
    *,
    place: Place,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> Place:
    """Archivuj aktivní místo."""

    candidate = get_place_for_change(place=place, actor=actor)
    return archive_place(
        place=candidate,
        archived_by=_require_actor(actor=actor, updating=True),
        reason=reason,
    )


@transaction.atomic
def restore_visible_place(
    *,
    place: Place,
    actor: AbstractBaseUser | AnonymousUser,
) -> Place:
    """Obnov archivované místo."""

    candidate = get_place_for_change(place=place, actor=actor, archived=True)
    return restore_archived_place(place=candidate)
