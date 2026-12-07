"""Actor-aware čtení alternativních jmen osoby."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser

from common.choices import AccessLevel
from common.permissions import (
    can_view_access_level,
    require_active_actor_permission,
)

from .models import Person, PersonName

__all__ = (
    "PERSON_NAME_CHANGE_PERMISSION",
    "get_archived_person_names",
    "get_visible_person_names",
)

PERSON_NAME_CHANGE_PERMISSION = "people.change_personname"


def _visible_levels(actor: AbstractBaseUser | AnonymousUser) -> tuple[str, ...]:
    return tuple(
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=level)
    )


def _names(*, person: Person, actor, archived: bool):
    if not isinstance(person, Person) or person.pk is None:
        raise Person.DoesNotExist
    return (
        PersonName.objects.filter(
            person_id=person.pk,
            access_level__in=_visible_levels(actor),
            archived_at__isnull=not archived,
            deleted_at__isnull=True,
        )
        .select_related("name_type")
    )


def get_visible_person_names(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> list[PersonName]:
    """Aktivní jména osoby, která actor smí vidět podle přístupové úrovně.

    Osobu musí volající předem ověřit actor-aware selectorem osoby.
    """

    return list(
        _names(person=person, actor=actor, archived=False).order_by(
            "name_type__sort_order", "value", "pk"
        )
    )


def get_archived_person_names(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> list[PersonName]:
    """Archiv jmen osoby; jen s oprávněním upravovat jména (jinak 403/404)."""

    current_actor = require_active_actor_permission(
        actor=actor,
        permission=PERSON_NAME_CHANGE_PERMISSION,
        denial_message="K archivu jmen nemáte oprávnění.",
    )
    return list(
        _names(person=person, actor=current_actor, archived=True).order_by(
            "-archived_at", "-pk"
        )
    )

