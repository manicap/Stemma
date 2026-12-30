"""Actor-aware hranice zápisu míst."""

from dataclasses import dataclass, replace

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from common.permissions import (
    can_trash_item,
    can_view_access_level,
    can_view_all_trash,
    require_active_actor_permission,
)
from people.models import Person

from .models import PersonGraveSite, Place, PlaceType, Residence
from .place_selectors import PLACE_CHANGE_PERMISSION, find_visible_places_by_name
from .place_services import (
    PlaceInput,
    archive_place,
    create_place,
    restore_archived_place,
    update_place,
)

__all__ = (
    "NewPlaceInput",
    "PLACE_ADD_PERMISSION",
    "archive_visible_place",
    "authorize_access_level",
    "authorize_selected_place",
    "create_visible_place",
    "duplicate_place_message",
    "get_place_for_change",
    "is_accessible_place",
    "load_person_for_write",
    "place_option_label",
    "load_trashed_record",
    "require_trash_author",
    "resolve_record_place",
    "restore_visible_place",
    "update_visible_place",
)

PLACE_ADD_PERMISSION = "places.add_place"
_DUPLICATE_NAMES_LIMIT = 5
# Chyby služby místa patří ve formuláři záznamu k polím nového místa.
_NEW_PLACE_ERROR_FIELDS = {
    "name": "new_place_name",
    "place_type": "new_place_type",
}


@dataclass(frozen=True, slots=True)
class NewPlaceInput:
    """Nové místo zadané přímo ve formuláři bydliště nebo hrobu."""

    name: str
    place_type: PlaceType
    confirm_duplicate: bool = False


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


def is_accessible_place(*, place: Place, actor: AbstractBaseUser) -> bool:
    """Vidí actor místo podle úrovně přístupu? Archivace viditelnost nemění."""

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
        or not is_accessible_place(place=loaded, actor=actor)
        or (loaded.archived_at is not None and loaded.pk != current_place_id)
    ):
        raise PermissionDenied("K použití tohoto místa nemáte oprávnění.")
    return loaded


def place_option_label(place: Place) -> str:
    """Rozlišitelný popis místa z actor-aware selektoru (shodné názvy)."""

    details = [
        detail
        for detail in (
            place.place_type.name if place.place_type else "",
            place.presentation_parent_name or "",
            "archivované" if place.archived_at else "",
        )
        if detail
    ]
    return f"{place.name} ({', '.join(details)})" if details else place.name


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
    labels = [place_option_label(place) for place in places]
    return (
        f"Místo s tímto názvem už existuje: {'; '.join(labels)}. "
        "Chcete-li založit další, zaškrtněte „Přesto vytvořit“."
    )


def authorize_access_level(*, access_level: str, actor) -> None:
    """Actor nesmí nastavit úroveň, kterou sám nevidí."""

    if not can_view_access_level(actor=actor, access_level=access_level):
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
    authorize_access_level(
        access_level=data.access_level,
        actor=current_actor,
    )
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
        or not is_accessible_place(place=loaded, actor=current_actor)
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
    authorize_access_level(
        access_level=data.access_level,
        actor=current_actor,
    )
    parent = authorize_selected_place(
        place=data.parent,
        actor=current_actor,
        current_place_id=candidate.parent_id,
    )
    if (
        parent is None
        and candidate.parent is not None
        and not is_accessible_place(place=candidate.parent, actor=current_actor)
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


def load_person_for_write(
    *,
    person: Person,
    actor: AbstractBaseUser,
) -> Person:
    """Zamkni aktivní viditelnou osobu, jinak selži jako neexistující."""

    loaded = (
        Person.objects.select_for_update()
        .filter(
            pk=getattr(person, "pk", None),
            archived_at__isnull=True,
            deleted_at__isnull=True,
        )
        .first()
    )
    if loaded is None or not can_view_access_level(
        actor=actor,
        access_level=loaded.access_level,
    ):
        raise Person.DoesNotExist
    return loaded


@transaction.atomic
def resolve_record_place(
    *,
    place: Place | None,
    new_place: NewPlaceInput | None,
    access_level: str,
    actor: AbstractBaseUser,
    current_place_id: int | None = None,
) -> Place | None:
    """Vrať vybrané místo záznamu, nebo založ nové v téže transakci.

    Nové místo přebírá úroveň přístupu záznamu, aby název místa skrytého
    záznamu neprozradila sekce Místa.
    """

    if new_place is None:
        return authorize_selected_place(
            place=place,
            actor=actor,
            current_place_id=current_place_id,
        )
    if place is not None:
        raise ValidationError(
            {
                "new_place_name": ValidationError(
                    "Vyberte místo ze seznamu, nebo zadejte nové, ne obojí.",
                    code="place_choice_ambiguous",
                )
            }
        )
    try:
        return create_visible_place(
            data=PlaceInput(
                name=new_place.name,
                place_type=new_place.place_type,
                access_level=access_level,
            ),
            actor=actor,
            confirm_duplicate=new_place.confirm_duplicate,
        )
    except ValidationError as error:
        raise ValidationError(
            {
                _NEW_PLACE_ERROR_FIELDS.get(field, field): errors
                for field, errors in error.error_dict.items()
            }
        ) from None


def require_trash_author(
    *,
    record: Residence | PersonGraveSite,
    actor: AbstractBaseUser,
) -> None:
    """Do koše smí jen autor záznamu nebo admin koše (jinak 403)."""

    if not can_trash_item(actor=actor, created_by_id=record.created_by_id):
        raise PermissionDenied(
            "Záznam smí smazat jen jeho autor nebo správce koše."
        )


def load_trashed_record(
    *,
    record: Residence | PersonGraveSite,
    actor: AbstractBaseUser,
) -> Residence | PersonGraveSite:
    """Zamkni záznam v koši, který actor smí spravovat, jinak selži (404).

    Koš je osobní: vlastník (``deleted_by``) a admin (``can_view_all_trash``).
    """

    model = type(record)
    candidate = (
        model.objects.select_for_update()
        .filter(pk=record.pk, deleted_at__isnull=False)
        .first()
    )
    if candidate is None:
        raise model.DoesNotExist
    levels = [candidate.access_level, candidate.person.access_level]
    if isinstance(candidate, PersonGraveSite):
        levels.append(candidate.grave_site.access_level)
    if not (
        candidate.deleted_by_id == actor.pk or can_view_all_trash(actor=actor)
    ) or not all(
        can_view_access_level(actor=actor, access_level=level)
        for level in levels
    ):
        raise model.DoesNotExist
    return candidate
