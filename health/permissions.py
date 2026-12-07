"""Centralizovaná actor-aware policy zdravotních informací."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db.models import Q

from common.choices import AccessLevel
from common.permissions import can_view_access_level, can_view_all_trash

__all__ = (
    "can_view_health_record_access",
    "get_archived_health_record_management_filter",
    "get_health_record_visibility_filter",
    "get_soft_deleted_health_record_management_filter",
)

_ALLOWED_HEALTH_ACCESS_LEVELS = (
    AccessLevel.RESTRICTED,
    AccessLevel.ADMIN_ONLY,
)


def can_view_health_record_access(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    access_level: str,
) -> bool:
    """Vyhodnoť health access přes jedinou rozšiřitelnou doménovou hranici."""

    if access_level not in _ALLOWED_HEALTH_ACCESS_LEVELS:
        raise ValidationError(
            {
                "access_level": ValidationError(
                    "Zdravotní záznam nesmí být přístupnější než omezený "
                    "obsah.",
                    code="health_access_too_broad",
                )
            }
        )
    return can_view_access_level(actor=actor, access_level=access_level)


def _get_health_record_content_filter(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> Q:
    visible_health_levels = tuple(
        access_level
        for access_level in _ALLOWED_HEALTH_ACCESS_LEVELS
        if can_view_health_record_access(
            actor=actor,
            access_level=access_level,
        )
    )
    visible_person_levels = tuple(
        access_level
        for access_level in AccessLevel.values
        if can_view_access_level(actor=actor, access_level=access_level)
    )
    return Q(
        access_level__in=visible_health_levels,
        record_type__is_active=True,
        person__access_level__in=visible_person_levels,
        person__archived_at__isnull=True,
        person__deleted_at__isnull=True,
    )


def get_health_record_visibility_filter(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> Q:
    """Sestav actor-aware access a aktivní lifecycle filtr HealthRecord."""

    return _get_health_record_content_filter(actor=actor) & Q(
        archived_at__isnull=True,
        deleted_at__isnull=True,
    )


def get_archived_health_record_management_filter(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> Q:
    """Sestav access filtr pouze pro archivované, neodstraněné záznamy."""

    return _get_health_record_content_filter(actor=actor) & Q(
        archived_at__isnull=False,
        deleted_at__isnull=True,
    )


def get_soft_deleted_health_record_management_filter(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> Q:
    """Sestav access filtr pouze pro odstraněné, nearchivované záznamy.

    Doplněk A k ACP-011: smazaný záznam vidí jen ten, kdo ho smazal
    (``deleted_by``), a admin Koše; záznam bez ``deleted_by`` jen admin.
    """

    return (
        _get_health_record_content_filter(actor=actor)
        & _trash_owner_filter(actor=actor)
        & Q(archived_at__isnull=True, deleted_at__isnull=False)
    )


def _trash_owner_filter(
    *,
    actor: AbstractBaseUser | AnonymousUser,
) -> Q:
    if can_view_all_trash(actor=actor):
        return Q()
    actor_id = getattr(actor, "pk", None)
    if not getattr(actor, "is_authenticated", False) or actor_id is None:
        return Q(pk__in=())
    return Q(deleted_by_id=actor_id)
