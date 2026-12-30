"""Prezentace bydlišť osoby a jejích vazeb na hrob: akce na kartě a položky archivu.

Modul nezná HTTP. Pracuje nad actor-aware selektory aplikace ``places`` a
počet jeho dotazů nezávisí na počtu záznamů.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied
from django.urls import reverse

from common.permissions import (
    can_trash_item,
    can_view_all_trash,
    require_active_actor_permission,
)
from materials.selectors import PurgeLinks, get_residence_purge_links
from places.grave_selectors import describe_grave_site
from places.grave_use_cases import (
    GRAVE_LINK_ADD_PERMISSION,
    GRAVE_LINK_CHANGE_PERMISSION,
    GRAVE_SITE_ADD_PERMISSION,
    GRAVE_SITE_CHANGE_PERMISSION,
    archive_person_grave_link,
    get_person_grave_link_for_change,
    purge_trashed_grave_link,
    restore_person_grave_link,
    restore_trashed_grave_link,
    trash_person_grave_link,
)
from places.models import PersonGraveSite, Place, Residence
from places.place_selectors import (
    RESIDENCE_CHANGE_PERMISSION,
    actor_has_permission,
    get_visible_access_levels,
    visible_place_name,
)
from places.residence_use_cases import (
    RESIDENCE_ADD_PERMISSION,
    archive_person_residence,
    get_person_residence_for_change,
    purge_trashed_residence,
    restore_person_residence,
    restore_trashed_residence,
    trash_person_residence,
)
from places.selectors import (
    get_visible_person_grave_site_links,
    get_visible_person_residences,
)

from .models import Person

__all__ = (
    "GRAVE_LINK_KIND",
    "RECORD_KINDS",
    "RESIDENCE_KIND",
    "RecordKind",
    "archived_record_count",
    "archived_record_entries",
    "archived_record_sections",
    "grave_link_card_context",
    "residence_card_context",
)


@dataclass(frozen=True, slots=True)
class RecordKind:
    """Popis jednoho druhu záznamu pro společný archiv, koš a potvrzení."""

    slug: str
    model: type
    tab: str
    card_url_name: str
    change_permission: str
    noun: str
    eyebrow: str
    archive_heading: str
    archive_section: str
    archive_empty: str
    visible_records: Callable
    get_for_change: Callable
    archive: Callable
    restore: Callable
    describe: Callable
    is_manageable: Callable
    trash: Callable
    restore_trashed: Callable
    purge: Callable
    purge_links: Callable
    trash_slug: str
    trash_label: str
    trash_relations: tuple[str, ...]
    # Další úrovně přístupu, které musí actor vidět i v koši.
    trash_access_fields: tuple[str, ...] = ()

    def url(self, action: str, *args: object) -> str:
        return reverse(f"people:{self.slug}-{action}", args=args)


def _is_visible_place(place: Place | None, levels: tuple[str, ...]) -> bool:
    return (
        place is not None
        and place.deleted_at is None
        and place.access_level in levels
    )


def _residence_is_manageable(
    residence: Residence,
    levels: tuple[str, ...],
) -> bool:
    """Bydliště se skrytým místem nelze měnit, akce se proto nenabízejí."""

    return residence.place_id is None or _is_visible_place(
        residence.place, levels
    )


def _describe_residence(
    residence: Residence,
    levels: tuple[str, ...],
) -> dict[str, object]:
    parts = []
    if _is_visible_place(residence.place, levels):
        parts.append(residence.place.name)
    if residence.address_text:
        parts.append(residence.address_text)
    return {
        "type_label": residence.residence_type.name,
        "title": ", ".join(parts) or residence.residence_type.name,
        "lines": (),
        "residence": residence,
    }


RESIDENCE_KIND = RecordKind(
    slug="residence",
    model=Residence,
    tab="residences",
    card_url_name="people:residences",
    change_permission=RESIDENCE_CHANGE_PERMISSION,
    noun="bydliště",
    eyebrow="Bydliště",
    archive_heading="Archiv bydlišť",
    archive_section="Archivovaná bydliště",
    archive_empty="Žádná archivovaná bydliště",
    visible_records=get_visible_person_residences,
    get_for_change=lambda *, person, record, actor, archived: (
        get_person_residence_for_change(
            person=person,
            residence=record,
            actor=actor,
            archived=archived,
        )
    ),
    archive=archive_person_residence,
    restore=restore_person_residence,
    trash=trash_person_residence,
    restore_trashed=restore_trashed_residence,
    purge=purge_trashed_residence,
    purge_links=lambda *, actor, record_ids: get_residence_purge_links(
        actor=actor, residence_ids=record_ids
    ),
    trash_slug="bydliste",
    trash_label="Bydliště",
    trash_relations=("residence_type", "place"),
    describe=_describe_residence,
    is_manageable=_residence_is_manageable,
)


def _describe_grave_link(
    link: PersonGraveSite,
    levels: tuple[str, ...],
) -> dict[str, object]:
    title, lines = describe_grave_site(link.grave_site, levels)
    return {
        "type_label": link.grave_site.grave_site_type.name,
        "title": title,
        "trash_title": f"{title} ({link.role.name})",
        "lines": (f"Role: {link.role.name}", *lines),
    }


GRAVE_LINK_KIND = RecordKind(
    slug="grave-link",
    model=PersonGraveSite,
    tab="grave_sites",
    card_url_name="people:grave-sites",
    change_permission=GRAVE_LINK_CHANGE_PERMISSION,
    noun="vazbu na hrob",
    eyebrow="Hrobová místa",
    archive_heading="Archiv hrobových míst",
    archive_section="Archivované vazby na hrob",
    archive_empty="Žádné archivované vazby na hrob",
    visible_records=get_visible_person_grave_site_links,
    get_for_change=get_person_grave_link_for_change,
    archive=archive_person_grave_link,
    restore=restore_person_grave_link,
    describe=_describe_grave_link,
    # Vazba místo hrobu nemění, takže ji skryté místo neblokuje.
    is_manageable=lambda link, levels: True,
    trash=trash_person_grave_link,
    restore_trashed=restore_trashed_grave_link,
    purge=purge_trashed_grave_link,
    # Vazba na hrob nemá vlastní přílohy ani zdroje, nic se neodpojuje.
    purge_links=lambda *, actor, record_ids: {
        pk: PurgeLinks() for pk in record_ids
    },
    trash_slug="vazba-na-hrob",
    trash_label="Vazba na hrob",
    trash_relations=(
        "role",
        "grave_site__place",
        "grave_site__grave_site_type",
    ),
    trash_access_fields=("grave_site__access_level",),
)
RECORD_KINDS = {
    kind.slug: kind for kind in (RESIDENCE_KIND, GRAVE_LINK_KIND)
}


def _trash_url(
    *,
    kind: RecordKind,
    record,
    actor,
    is_trash_admin: bool,
) -> str:
    """Adresa smazání; smí ho jen autor záznamu a admin koše."""

    if not can_trash_item(
        actor=actor,
        created_by_id=record.created_by_id,
        is_trash_admin=is_trash_admin,
    ):
        return ""
    return kind.url("trash", record.person_id, record.pk)


def _archived_records(*, kind: RecordKind, person: Person, actor):
    """Archiv vidí jen držitel oprávnění k úpravě daného druhu záznamu."""

    current_actor = require_active_actor_permission(
        actor=actor,
        permission=kind.change_permission,
        denial_message="K archivu nemáte oprávnění.",
    )
    return (
        kind.visible_records(person=person, actor=current_actor)
        .filter(archived_at__isnull=False)
        .order_by("-archived_at", "-pk")
    )


def archived_record_entries(
    *,
    kind: RecordKind,
    person: Person,
    actor,
) -> list[dict[str, object]]:
    """Položky archivu jednoho druhu; bez oprávnění ``PermissionDenied``."""

    records = _archived_records(kind=kind, person=person, actor=actor)
    levels = get_visible_access_levels(actor)
    is_trash_admin = can_view_all_trash(actor=actor)
    entries = []
    for record in records:
        manageable = kind.is_manageable(record, levels)
        entries.append(
            kind.describe(record, levels)
            | {
                "record": record,
                "restore_url": (
                    kind.url("restore", person.pk, record.pk)
                    if manageable
                    else ""
                ),
                "trash_url": (
                    _trash_url(
                        kind=kind,
                        record=record,
                        actor=actor,
                        is_trash_admin=is_trash_admin,
                    )
                    if manageable
                    else ""
                ),
            }
        )
    return entries


def archived_record_sections(*, person: Person, actor) -> list[dict]:
    """Oddíly souhrnného archivu osoby, na které má actor oprávnění."""

    sections = []
    for kind in RECORD_KINDS.values():
        try:
            entries = archived_record_entries(
                kind=kind, person=person, actor=actor
            )
        except PermissionDenied:
            continue
        sections.append({"kind": kind, "entries": entries})
    return sections


def archived_record_count(*, person: Person, actor) -> int | None:
    """Počet položek v archivech actora; ``None`` bez přístupu."""

    counts = []
    for kind in RECORD_KINDS.values():
        try:
            counts.append(
                _archived_records(
                    kind=kind, person=person, actor=actor
                ).count()
            )
        except PermissionDenied:
            continue
    return sum(counts) if counts else None


def _card_context(
    *,
    kind: RecordKind,
    person: Person,
    actor,
    records: list,
) -> dict[str, object]:
    """Doplň záznamům adresy povolených akcí a vrať údaje o archivu."""

    can_change = actor_has_permission(
        actor=actor, permission=kind.change_permission
    )
    levels = get_visible_access_levels(actor) if can_change else ()
    is_trash_admin = can_change and can_view_all_trash(actor=actor)
    for record in records:
        manageable = can_change and kind.is_manageable(record, levels)
        record.edit_url = (
            kind.url("edit", person.pk, record.pk) if manageable else ""
        )
        record.archive_url = (
            kind.url("archive", person.pk, record.pk) if manageable else ""
        )
        record.trash_url = (
            _trash_url(
                kind=kind,
                record=record,
                actor=actor,
                is_trash_admin=is_trash_admin,
            )
            if manageable
            else ""
        )
    return {
        "active_person_tab": kind.tab,
        "record_archive_url": (
            kind.url("archive-list", person.pk) if can_change else ""
        ),
        "record_archive_count": (
            _archived_records(kind=kind, person=person, actor=actor).count()
            if can_change
            else 0
        ),
    }


def residence_card_context(
    *,
    person: Person,
    actor,
    residences,
) -> dict[str, object]:
    """Kontext karty Bydliště nad již autorizovaným výběrem."""

    records = list(residences)
    levels = get_visible_access_levels(actor)
    for residence in records:
        residence.place_name = visible_place_name(residence.place, levels)
    return _card_context(
        kind=RESIDENCE_KIND, person=person, actor=actor, records=records
    ) | {
        "residences": records,
        "residence_create_url": (
            RESIDENCE_KIND.url("create", person.pk)
            if actor_has_permission(
                actor=actor, permission=RESIDENCE_ADD_PERMISSION
            )
            else ""
        ),
    }


def grave_link_card_context(
    *,
    person: Person,
    actor,
    links,
) -> dict[str, object]:
    """Kontext karty Hrobová místa nad již autorizovaným výběrem."""

    records = list(links)
    context = _card_context(
        kind=GRAVE_LINK_KIND, person=person, actor=actor, records=records
    )
    can_change_site = actor_has_permission(
        actor=actor, permission=GRAVE_SITE_CHANGE_PERMISSION
    )
    levels = get_visible_access_levels(actor)
    for link in records:
        place = link.grave_site.place
        link.place_name = visible_place_name(place, levels)
        link.edit_label = "Upravit vazbu"
        link.site_edit_url = (
            GRAVE_LINK_KIND.url("site-edit", person.pk, link.pk)
            if can_change_site
            and (place is None or _is_visible_place(place, levels))
            else ""
        )
    can_add_link = actor_has_permission(
        actor=actor, permission=GRAVE_LINK_ADD_PERMISSION
    )
    can_add_site = can_add_link and actor_has_permission(
        actor=actor, permission=GRAVE_SITE_ADD_PERMISSION
    )
    return context | {
        "grave_site_links": records,
        "grave_create_url": (
            GRAVE_LINK_KIND.url("create", person.pk) if can_add_site else ""
        ),
        "grave_picker_url": (
            GRAVE_LINK_KIND.url("picker", person.pk) if can_add_link else ""
        ),
    }
