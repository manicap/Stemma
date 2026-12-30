"""Prezentace bydlišť osoby: akce na kartě a položky archivu.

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
from materials.selectors import get_residence_purge_links
from places.models import Place, Residence
from places.place_selectors import (
    RESIDENCE_CHANGE_PERMISSION,
    actor_has_permission,
    get_visible_access_levels,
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
from places.selectors import get_visible_person_residences

from .models import Person

__all__ = (
    "RECORD_KINDS",
    "RecordKind",
    "archived_record_count",
    "archived_record_entries",
    "archived_record_sections",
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
    trash: Callable
    restore_trashed: Callable
    purge: Callable
    purge_links: Callable
    trash_slug: str
    trash_label: str
    trash_relations: tuple[str, ...]
    describe: Callable
    is_manageable: Callable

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
RECORD_KINDS = {kind.slug: kind for kind in (RESIDENCE_KIND,)}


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
