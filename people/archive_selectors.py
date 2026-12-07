"""Čtecí dotazy archivu vztahů osoby (jen pro správce vztahů)."""

from dataclasses import dataclass

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.db.models import Q

from common.choices import AccessLevel
from common.permissions import (
    can_view_access_level,
    require_active_actor_permission,
)

from .models import Person, Relationship
from .selectors import (
    get_relationship_kind_label,
    get_visible_people,
    get_visible_person,
)

__all__ = (
    "ArchivedRelationshipItem",
    "get_archived_person_relationship",
    "get_archived_person_relationships",
)


@dataclass(frozen=True, slots=True)
class ArchivedRelationshipItem:
    relationship: Relationship
    counterpart: Person
    kind_label: str


def get_archived_person_relationships(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> list[ArchivedRelationshipItem]:
    """Vrať archivované vazby viditelné osoby jen pro správce vztahů.

    Vyžaduje ``people.change_relationship``. Vazba, jejíž protistrana není
    pro actora viditelná, se v seznamu neobjeví.
    """

    from .use_cases import PERSON_RELATIONSHIP_TYPE_CODES

    current_actor = require_active_actor_permission(
        actor=actor,
        permission="people.change_relationship",
        denial_message="K archivu vztahů nemáte oprávnění.",
    )
    current_person = get_visible_person(
        person_id=person.pk,
        actor=current_actor,
    )
    visible_levels = tuple(
        level
        for level in AccessLevel.values
        if can_view_access_level(actor=current_actor, access_level=level)
    )
    relationships = list(
        Relationship.objects.filter(
            Q(person_a=current_person) | Q(person_b=current_person),
            relationship_type__code__in=PERSON_RELATIONSHIP_TYPE_CODES,
            relationship_type__is_system=True,
            access_level__in=visible_levels,
            archived_at__isnull=False,
            deleted_at__isnull=True,
        )
        .select_related("relationship_type", "person_a", "person_b")
        .order_by("-archived_at", "-pk")
    )
    counterpart_ids = {
        item.person_b_id
        if item.person_a_id == current_person.pk
        else item.person_a_id
        for item in relationships
    }
    visible_ids = set(
        get_visible_people(actor=current_actor)
        .filter(pk__in=counterpart_ids)
        .values_list("pk", flat=True)
    )
    items = []
    for relationship in relationships:
        is_a = relationship.person_a_id == current_person.pk
        counterpart = relationship.person_b if is_a else relationship.person_a
        if counterpart.pk not in visible_ids:
            continue
        label = get_relationship_kind_label(
            relationship,
            person_id=current_person.pk,
        )
        items.append(
            ArchivedRelationshipItem(
                relationship=relationship,
                counterpart=counterpart,
                kind_label=label,
            )
        )
    return items


def get_archived_person_relationship(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
    relationship_id: int,
) -> ArchivedRelationshipItem:
    """Vrať jednu archivovanou vazbu pro potvrzení obnovy nebo selži."""

    for item in get_archived_person_relationships(person=person, actor=actor):
        if item.relationship.pk == relationship_id:
            return item
    raise Relationship.DoesNotExist
