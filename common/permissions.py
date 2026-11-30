"""Obecná pravidla viditelnosti podle přístupové úrovně."""

from typing import NoReturn

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError

from .choices import AccessLevel

__all__ = (
    "can_view_access_level",
    "can_trash_item",
    "can_view_all_trash",
    "require_active_actor_permission",
)

# DOČASNÉ PRAVIDLO (musí se změnit při deployi): koš ostatních uživatelů smí
# kromě superusera vidět i lokální demo správce, a to jen při DEBUG, aby šel
# koš otestovat bez superuživatelského účtu. Viz docs/06 (bod 212).
_TEMPORARY_TRASH_ADMIN_USERNAMES = frozenset({"stemma-demo-administrator"})

_REQUIRED_ACTOR_ATTRIBUTES = (
    "has_perm",
    "is_active",
    "is_authenticated",
    "is_superuser",
    "pk",
)
_ACCESS_LEVEL_PERMISSIONS = {
    AccessLevel.RESTRICTED: "accounts.view_restricted_content",
    AccessLevel.ADMIN_ONLY: "accounts.view_admin_only_content",
}


def _raise_permission_error(
    key: str,
    message: str,
    code: str,
) -> NoReturn:
    raise ValidationError(
        {key: ValidationError(message, code=code)}
    )


def _load_current_actor(
    actor: AbstractBaseUser,
) -> AbstractBaseUser:
    if actor.pk is None:
        _raise_permission_error(
            "actor",
            "Přihlášený uživatel musí být uložený a existovat v databázi.",
            "actor_unsaved",
        )

    user_model = get_user_model()
    try:
        return user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist:
        _raise_permission_error(
            "actor",
            "Přihlášený uživatel musí být uložený a existovat v databázi.",
            "actor_unsaved",
        )


def can_view_access_level(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    access_level: str,
) -> bool:
    """Rozhodni viditelnost úrovně podle aktuálního stavu actora."""

    if access_level not in AccessLevel.values:
        _raise_permission_error(
            "access_level",
            "Neznámá úroveň přístupu.",
            "invalid_access_level",
        )

    if (
        actor is None
        or any(
            not hasattr(actor, attribute)
            for attribute in _REQUIRED_ACTOR_ATTRIBUTES
        )
        or not callable(actor.has_perm)
    ):
        _raise_permission_error(
            "actor",
            "Actor není platným uživatelem ani anonymním návštěvníkem.",
            "actor_invalid",
        )

    if not actor.is_authenticated:
        return access_level == AccessLevel.PUBLIC

    current_actor = _load_current_actor(actor)
    if not current_actor.is_active:
        return access_level == AccessLevel.PUBLIC
    if access_level in (
        AccessLevel.PUBLIC,
        AccessLevel.AUTHENTICATED,
    ):
        return True
    if current_actor.is_superuser:
        return True

    return current_actor.has_perm(
        _ACCESS_LEVEL_PERMISSIONS[access_level]
    )


def can_view_all_trash(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> bool:
    """Smí actor vidět a spravovat koše všech uživatelů? (zatím jen admin)

    Pravidlo vychází z čerstvého stavu účtu: aktivní superuser; dočasně také
    lokální demo správce při ``DEBUG`` (viz ``_TEMPORARY_TRASH_ADMIN_USERNAMES``).
    """

    if actor is None or not getattr(actor, "is_authenticated", False):
        return False
    user_model = get_user_model()
    if getattr(actor, "pk", None) is None:
        return False
    try:
        current_actor = user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist:
        return False
    if not current_actor.is_active:
        return False
    if current_actor.is_superuser:
        return True
    return bool(
        settings.DEBUG
        and current_actor.get_username() in _TEMPORARY_TRASH_ADMIN_USERNAMES
    )


def can_trash_item(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    created_by_id: int | None,
    is_trash_admin: bool | None = None,
) -> bool:
    """Smí actor přesunout položku do koše? (autor, nebo admin koše)

    Položka bez autora (``created_by_id is None``) smí jen admin. Seznamy
    mohou předat již zjištěné ``is_trash_admin``, aby se účet nenačítal
    opakovaně.
    """

    if is_trash_admin is None:
        is_trash_admin = can_view_all_trash(actor=actor)
    if is_trash_admin:
        return True
    return (
        created_by_id is not None
        and getattr(actor, "is_authenticated", False)
        and getattr(actor, "pk", None) == created_by_id
    )


def require_active_actor_permission(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    permission: str,
    denial_message: str,
) -> AbstractBaseUser:
    """Vrať čerstvého aktivního actora s požadovaným Django oprávněním."""

    user_model = get_user_model()
    if (
        not isinstance(actor, user_model)
        or not getattr(actor, "is_authenticated", False)
        or getattr(actor, "pk", None) is None
    ):
        raise PermissionDenied(denial_message)
    try:
        current_actor = user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist as error:
        raise PermissionDenied(denial_message) from error
    if not current_actor.is_active or not current_actor.has_perm(permission):
        raise PermissionDenied(denial_message)
    return current_actor
