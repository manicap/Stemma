"""Actor-aware hranice zápisu hrobových míst a vazeb osoby na hrob."""

from dataclasses import replace

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import transaction

from common.permissions import (
    can_view_access_level,
    require_active_actor_permission,
)
from events.selectors import get_visible_person_life_event
from people.models import Person

from .grave_selectors import get_selectable_grave_sites
from .models import GraveSite, PersonGraveSite, PersonGraveSiteRole, Place
from .record_services import (
    archive_record,
    purge_record,
    restore_archived_record,
    restore_trashed_record,
    trash_record,
)
from .services import (
    GraveSiteInput,
    PersonGraveSiteInput,
    create_grave_site,
    create_person_grave_site,
    update_grave_site,
    update_person_grave_site,
)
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
    "GRAVE_LINK_ADD_PERMISSION",
    "GRAVE_LINK_CHANGE_PERMISSION",
    "GRAVE_SITE_ADD_PERMISSION",
    "GRAVE_SITE_CHANGE_PERMISSION",
    "archive_person_grave_link",
    "create_person_grave_link",
    "create_person_grave_site_with_link",
    "get_funeral_place_for_grave",
    "get_person_grave_link_for_change",
    "get_shared_grave_site_for_change",
    "purge_trashed_grave_link",
    "restore_person_grave_link",
    "restore_trashed_grave_link",
    "trash_person_grave_link",
    "update_person_grave_link",
    "update_shared_grave_site",
)

GRAVE_SITE_ADD_PERMISSION = "places.add_gravesite"
GRAVE_SITE_CHANGE_PERMISSION = "places.change_gravesite"
GRAVE_LINK_ADD_PERMISSION = "places.add_persongravesite"
GRAVE_LINK_CHANGE_PERMISSION = "places.change_persongravesite"

_SHARED_GRAVE_MESSAGE = (
    "Údaje tohoto hrobového místa nemůžete upravit, protože nemáte přístup "
    "ke všem souvisejícím záznamům."
)


def _require_actor(
    *,
    actor: AbstractBaseUser | AnonymousUser,
    permission: str,
) -> AbstractBaseUser:
    return require_active_actor_permission(
        actor=actor,
        permission=permission,
        denial_message="K zápisu hrobových míst nemáte oprávnění.",
    )


def _require_unique_link(
    *,
    person: Person,
    grave_site: GraveSite,
    role: PersonGraveSiteRole,
    exclude_pk: int | None = None,
    include_archived: bool = True,
) -> None:
    """Odmítni druhou aktivní vazbu téže osoby, hrobu a role."""

    links = PersonGraveSite.objects.filter(
        person_id=person.pk,
        grave_site_id=grave_site.pk,
        role_id=role.pk,
        deleted_at__isnull=True,
    ).exclude(pk=exclude_pk)
    if links.filter(archived_at__isnull=True).exists():
        message, code = (
            "Osoba už má u tohoto hrobu aktivní vazbu se stejnou rolí.",
            "duplicate_grave_link",
        )
    elif include_archived and links.exists():
        message, code = (
            "Stejná vazba osoby na tento hrob je v archivu; obnovte ji.",
            "duplicate_archived_grave_link",
        )
    else:
        return
    raise ValidationError(
        {NON_FIELD_ERRORS: ValidationError(message, code=code)}
    )


def get_funeral_place_for_grave(
    *,
    person: Person,
    actor: AbstractBaseUser | AnonymousUser,
) -> Place | None:
    """Místo z viditelného aktivního pohřbu jako předvyplněná hodnota.

    Pohřeb a hrob se v databázi nepropojují; uživatel návrh může změnit.
    """

    funeral = get_visible_person_life_event(
        person=person,
        actor=actor,
        event_type_code="funeral",
    )
    place = funeral.place if funeral is not None else None
    if (
        place is None
        or place.archived_at is not None
        or not is_accessible_place(place=place, actor=actor)
    ):
        return None
    return place


@transaction.atomic
def create_person_grave_link(
    *,
    person: Person,
    grave_site: GraveSite,
    data: PersonGraveSiteInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonGraveSite:
    """Připoj osobu k existujícímu viditelnému nearchivovanému hrobu."""

    current_actor = _require_actor(
        actor=actor, permission=GRAVE_LINK_ADD_PERMISSION
    )
    current_person = load_person_for_write(person=person, actor=current_actor)
    authorize_access_level(
        access_level=data.access_level, actor=current_actor
    )
    current_site = (
        get_selectable_grave_sites(actor=current_actor)
        .select_for_update()
        .filter(pk=getattr(grave_site, "pk", None))
        .first()
    )
    if current_site is None:
        raise GraveSite.DoesNotExist
    _require_unique_link(
        person=current_person, grave_site=current_site, role=data.role
    )
    return create_person_grave_site(
        data=replace(data, person=current_person, grave_site=current_site),
        created_by=current_actor,
    )


@transaction.atomic
def create_person_grave_site_with_link(
    *,
    person: Person,
    data: GraveSiteInput,
    role: PersonGraveSiteRole,
    actor: AbstractBaseUser | AnonymousUser,
    link_note: str = "",
    new_place: NewPlaceInput | None = None,
) -> PersonGraveSite:
    """Založ hrob, vazbu osoby a případně i místo v jedné transakci.

    Vazba přebírá přístup a ověření nového hrobu; dál se upravují zvlášť.
    """

    _require_actor(actor=actor, permission=GRAVE_LINK_ADD_PERMISSION)
    current_actor = _require_actor(
        actor=actor, permission=GRAVE_SITE_ADD_PERMISSION
    )
    current_person = load_person_for_write(person=person, actor=current_actor)
    authorize_access_level(
        access_level=data.access_level, actor=current_actor
    )
    place = resolve_record_place(
        place=data.place,
        new_place=new_place,
        access_level=data.access_level,
        actor=current_actor,
    )
    grave_site = create_grave_site(
        data=replace(data, place=place),
        created_by=current_actor,
    )
    return create_person_grave_site(
        data=PersonGraveSiteInput(
            person=current_person,
            grave_site=grave_site,
            role=role,
            note=link_note,
            access_level=data.access_level,
            verification_status=data.verification_status,
        ),
        created_by=current_actor,
    )


def _load_link(
    *,
    person: Person,
    link: PersonGraveSite,
    actor: AbstractBaseUser,
    archived: bool | None,
) -> PersonGraveSite:
    """Zamkni viditelnou vazbu osoby, jinak selži jako neexistující."""

    current_person = load_person_for_write(person=person, actor=actor)
    candidate = (
        PersonGraveSite.objects.select_for_update()
        .select_related(
            "person",
            "role",
            "grave_site__place",
            "grave_site__grave_site_type",
        )
        .filter(
            pk=getattr(link, "pk", None),
            person=current_person,
            deleted_at__isnull=True,
            grave_site__deleted_at__isnull=True,
        )
        .first()
    )
    if (
        candidate is None
        or (
            archived is not None
            and (candidate.archived_at is not None) != archived
        )
        or not all(
            can_view_access_level(actor=actor, access_level=level)
            for level in (
                candidate.access_level,
                candidate.grave_site.access_level,
            )
        )
    ):
        raise PersonGraveSite.DoesNotExist
    return candidate


@transaction.atomic
def get_person_grave_link_for_change(
    *,
    person: Person,
    record: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
    archived: bool | None = False,
) -> PersonGraveSite:
    """Vrať vazbu osoby na hrob, kterou actor smí měnit."""

    return _load_link(
        person=person,
        link=record,
        actor=_require_actor(
            actor=actor, permission=GRAVE_LINK_CHANGE_PERMISSION
        ),
        archived=archived,
    )


@transaction.atomic
def update_person_grave_link(
    *,
    person: Person,
    link: PersonGraveSite,
    data: PersonGraveSiteInput,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonGraveSite:
    """Uprav roli, poznámku, přístup a ověření; osoba ani hrob se nemění."""

    candidate = get_person_grave_link_for_change(
        person=person, record=link, actor=actor
    )
    authorize_access_level(access_level=data.access_level, actor=actor)
    if data.role.pk != candidate.role_id:
        _require_unique_link(
            person=candidate.person,
            grave_site=candidate.grave_site,
            role=data.role,
            exclude_pk=candidate.pk,
        )
    return update_person_grave_site(
        link=candidate,
        data=replace(
            data,
            person=candidate.person,
            grave_site=candidate.grave_site,
        ),
    )


@transaction.atomic
def archive_person_grave_link(
    *,
    person: Person,
    record: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> PersonGraveSite:
    """Archivuj aktivní vazbu osoby na hrob; hrob samotný zůstává."""

    candidate = get_person_grave_link_for_change(
        person=person, record=record, actor=actor
    )
    return archive_record(
        record=candidate,
        archived_by=_require_actor(
            actor=actor, permission=GRAVE_LINK_CHANGE_PERMISSION
        ),
        reason=reason,
    )


@transaction.atomic
def restore_person_grave_link(
    *,
    person: Person,
    record: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonGraveSite:
    """Obnov archivovanou vazbu, pokud nevznikne aktivní duplicita."""

    candidate = get_person_grave_link_for_change(
        person=person, record=record, actor=actor, archived=True
    )
    _require_unique_link(
        person=candidate.person,
        grave_site=candidate.grave_site,
        role=candidate.role,
        exclude_pk=candidate.pk,
        include_archived=False,
    )
    return restore_archived_record(record=candidate)


@transaction.atomic
def get_shared_grave_site_for_change(
    *,
    person: Person,
    link: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
) -> GraveSite:
    """Vrať společný hrob, který actor smí upravit pro všechny jeho osoby.

    Hrob s místem, které actor nevidí, se chová jako neexistující. Nevidí-li
    některou z napojených osob, úprava se odmítne obecnou hláškou bez počtu
    a jmen.
    """

    current_actor = _require_actor(
        actor=actor, permission=GRAVE_SITE_CHANGE_PERMISSION
    )
    grave_site = _load_link(
        person=person, link=link, actor=current_actor, archived=False
    ).grave_site
    if grave_site.place is not None and not is_accessible_place(
        place=grave_site.place, actor=current_actor
    ):
        raise PersonGraveSite.DoesNotExist
    sees_archived = current_actor.has_perm("people.view_archived_person")
    people = (
        Person.objects.select_for_update()
        .filter(
            pk__in=PersonGraveSite.objects.filter(
                grave_site=grave_site,
                deleted_at__isnull=True,
            ).values("person_id"),
            deleted_at__isnull=True,
        )
    )
    if not all(
        can_view_access_level(
            actor=current_actor, access_level=other.access_level
        )
        and (other.archived_at is None or sees_archived)
        for other in people
    ):
        raise ValidationError(
            _SHARED_GRAVE_MESSAGE, code="shared_grave_restricted"
        )
    return grave_site


@transaction.atomic
def update_shared_grave_site(
    *,
    person: Person,
    link: PersonGraveSite,
    data: GraveSiteInput,
    actor: AbstractBaseUser | AnonymousUser,
    new_place: NewPlaceInput | None = None,
) -> GraveSite:
    """Uprav údaje hrobu společné všem osobám, které u něj jsou."""

    grave_site = get_shared_grave_site_for_change(
        person=person, link=link, actor=actor
    )
    authorize_access_level(access_level=data.access_level, actor=actor)
    place = resolve_record_place(
        place=data.place,
        new_place=new_place,
        access_level=data.access_level,
        actor=actor,
        current_place_id=grave_site.place_id,
    )
    return update_grave_site(
        grave_site=grave_site,
        data=replace(data, place=place),
    )


@transaction.atomic
def trash_person_grave_link(
    *,
    person: Person,
    record: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
    reason: str = "",
) -> PersonGraveSite:
    """Přesuň aktivní nebo archivovanou vazbu do osobního koše."""

    candidate = get_person_grave_link_for_change(
        person=person, record=record, actor=actor, archived=None
    )
    current_actor = _require_actor(
        actor=actor, permission=GRAVE_LINK_CHANGE_PERMISSION
    )
    require_trash_author(record=candidate, actor=current_actor)
    return trash_record(
        record=candidate, deleted_by=current_actor, reason=reason
    )


@transaction.atomic
def restore_trashed_grave_link(
    *,
    record: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
) -> PersonGraveSite:
    """Vrať vazbu z koše tam, odkud byla smazána.

    Obnova mezi aktivní vazby nesmí vytvořit aktivní duplicitu; u vazby
    z archivu se kontroluje až při obnově z archivu.
    """

    current_actor = _require_actor(
        actor=actor, permission=GRAVE_LINK_CHANGE_PERMISSION
    )
    candidate = load_trashed_record(record=record, actor=current_actor)
    if candidate.archived_at is None:
        _require_unique_link(
            person=candidate.person,
            grave_site=candidate.grave_site,
            role=candidate.role,
            exclude_pk=candidate.pk,
            include_archived=False,
        )
    return restore_trashed_record(record=candidate)


@transaction.atomic
def purge_trashed_grave_link(
    *,
    record: PersonGraveSite,
    actor: AbstractBaseUser | AnonymousUser,
) -> None:
    """Trvale smaž jen vazbu z koše; hrob, osoba i místo zůstávají."""

    current_actor = _require_actor(
        actor=actor, permission=GRAVE_LINK_CHANGE_PERMISSION
    )
    purge_record(record=load_trashed_record(record=record, actor=current_actor))
