"""Karta osoby na jedné stránce: Rodina, Život, přílohy, o osobě a zdraví.

Modul jen skládá zobrazení z actor-aware selektorů. Všechny počty, filtry
a prázdná políčka vycházejí pouze z viditelných záznamů, takže skrytý údaj
vypadá úplně stejně jako neexistující. Počet dotazů nezávisí na počtu
záznamů.
"""

from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlencode

from django.http import HttpRequest
from django.urls import reverse

from common.choices import Gender
from common.date_text import format_record_date
from events.life_events import get_life_event_kind
from events.selectors import get_visible_person_events
from health.use_cases import list_health_records
from materials.selectors import get_visible_person_attachment_links
from places.grave_selectors import describe_grave_site
from places.grave_use_cases import (
    GRAVE_LINK_ADD_PERMISSION,
    GRAVE_SITE_ADD_PERMISSION,
)
from places.place_selectors import (
    actor_has_permission,
    get_visible_access_levels,
)
from places.residence_use_cases import RESIDENCE_ADD_PERMISSION
from places.selectors import (
    get_visible_person_grave_site_links,
    get_visible_person_residences,
)

from .identity import life_years_text
from .place_record_cards import grave_link_card_context, residence_card_context

__all__ = (
    "PERSON_CARD_TEMPLATE",
    "person_add_groups",
    "person_can_add",
    "person_card_context",
    "person_life_places",
)

PERSON_CARD_TEMPLATE = "people/partials/person_card.html"

LIFE_LIMIT = 30
LIFE_PARAM = "zivot"
LIFE_ALL_PARAM = "vse"
_LIFE_FILTERS = (
    ("", "Vše", None),
    ("udalosti", "Události", "event"),
    ("bydliste", "Bydliště", "residence"),
    ("hroby", "Hroby", "grave"),
)
_PHOTO_LIMIT = 3
_FILE_LIMIT = 5
_PARENT_CODES = frozenset(
    {"biological_parent", "adoptive_parent", "step_parent", "foster_parent"}
)
_GENDER_ORDER = {Gender.MALE: 0, Gender.FEMALE: 1}


@dataclass(slots=True)
class LifeItem:
    """Jeden řádek časové osy Život."""

    kind: str
    kind_label: str
    when: str
    title: str
    details: list[str] = field(default_factory=list)
    url: str = ""
    actions: list[dict[str, str]] = field(default_factory=list)
    start: date | None = None
    end: date | None = None

    @property
    def sort_key(self):
        """Známá data, pak neznámá, hroby vždy poslední."""

        start = self.start or self.end
        return (
            self.kind == "grave",
            start is None,
            start or date.min,
            self.end or date.max,
        )


def _actions(*pairs: tuple[str, str | None]) -> list[dict[str, str]]:
    return [{"label": label, "url": url} for label, url in pairs if url]


def _event_item(event, person) -> LifeItem:
    details = []
    if event.title:
        details.append(event.event_type.name)
    place = ", ".join(
        filter(None, (event.presentation_place_name, event.location_detail))
    )
    details += [place, *event.companions, event.description]
    return LifeItem(
        kind="event",
        kind_label="Událost",
        when=format_record_date(event, "Datum neuvedeno"),
        title=event.card_title,
        details=[text for text in details if text],
        url=reverse("people:event-detail", args=(person.pk, event.pk)),
        actions=_actions(
            (event.life_edit_label, event.life_edit_url),
            ("Archivovat", event.life_archive_url),
            ("Smazat", event.life_trash_url),
        ),
        start=event.sort_date,
        end=event.sort_date_end,
    )


def _residence_item(residence) -> LifeItem:
    place = ", ".join(
        filter(None, (residence.place_name, residence.address_text))
    )
    return LifeItem(
        kind="residence",
        kind_label="Bydliště",
        when=format_record_date(residence, "Období neuvedeno"),
        title="Bydliště",
        details=[
            text
            for text in (place, residence.residence_type.name, residence.note)
            if text
        ],
        actions=_actions(
            ("Upravit", residence.edit_url),
            ("Archivovat", residence.archive_url),
            ("Smazat", residence.trash_url),
        ),
        start=residence.sort_date,
        end=residence.sort_date_end,
    )


def _grave_item(link, levels) -> LifeItem:
    title, lines = describe_grave_site(link.grave_site, levels)
    return LifeItem(
        kind="grave",
        kind_label="Hrob",
        when="hrob",
        title=title,
        details=[
            *lines,
            link.role.name,
            f"Stav: {link.grave_site.get_status_display()}",
            *([link.note] if link.note else []),
        ],
        actions=_actions(
            (link.edit_label, link.edit_url),
            ("Upravit hrob", link.site_edit_url),
            ("Archivovat", link.archive_url),
            ("Smazat", link.trash_url),
        ),
    )


def _visible_events(request: HttpRequest, person) -> list:
    """Události karty načtené v požadavku jen jednou (hlavička i osa)."""

    cached = getattr(request, "_stemma_card_events", None)
    if cached is None or cached[0] != person.pk:
        cached = (
            person.pk,
            list(
                get_visible_person_events(
                    person=person, actor=request.user
                ).select_related("place")
            ),
        )
        request._stemma_card_events = cached
    return cached[1]


def person_life_places(request: HttpRequest, person) -> dict[str, str]:
    """Viditelná místa narození a úmrtí do hlavičky."""

    from .views import _owned_life_event_kind_codes

    events = [
        event
        for event in _visible_events(request, person)
        if event.event_type.code in ("birth", "death")
    ]
    if not events:
        return {}
    owned = _owned_life_event_kind_codes(person=person, events=events)
    return {
        owned[event.pk]: event.presentation_place_name or ""
        for event in events
        if event.pk in owned
    }


def _life_context(
    request: HttpRequest,
    *,
    person,
    residences: list,
    graves: list,
    events: list,
    query: str,
) -> dict[str, object]:
    levels = get_visible_access_levels(request.user)
    items = sorted(
        [
            *(_event_item(event, person) for event in events),
            *(_residence_item(residence) for residence in residences),
            *(_grave_item(link, levels) for link in graves),
        ],
        key=lambda item: item.sort_key,
    )
    selected = request.GET.get(LIFE_PARAM, "")
    kinds = {value: kind for value, _label, kind in _LIFE_FILTERS}
    if selected not in kinds:
        selected = ""
    if kinds[selected]:
        items = [item for item in items if item.kind == kinds[selected]]
    base = reverse("people:detail", args=(person.pk,))

    def url(**params: str) -> str:
        suffix = "&".join(filter(None, (query, urlencode(params))))
        return f"{base}?{suffix}" if suffix else base

    show_all = request.GET.get(LIFE_ALL_PARAM) == "1"
    total = len(items)
    return {
        "life_items": items if show_all else items[:LIFE_LIMIT],
        "life_filters": [
            {
                "label": label,
                "url": url(**({LIFE_PARAM: value} if value else {})),
                "is_active": value == selected,
            }
            for value, label, _kind in _LIFE_FILTERS
        ],
        "life_total": total,
        "life_show_all_url": (
            url(
                **({LIFE_PARAM: selected} if selected else {}),
                **{LIFE_ALL_PARAM: "1"},
            )
            if total > LIFE_LIMIT and not show_all
            else ""
        ),
    }


def _family_context(
    request: HttpRequest,
    *,
    person,
    relationship_overview,
    relationships_by_id,
    add_urls: dict[str, str],
    facts_by_id: dict,
) -> dict[str, object]:
    """Rozděl viditelný přehled vztahů na rodiče, partnery, děti a ostatní."""

    groups: dict[str, list[dict[str, object]]] = {
        "parents": [],
        "partners": [],
        "children": [],
        "others": [],
    }

    def group_of(reason) -> str:
        code = reason["code"]
        if code in _PARENT_CODES and reason["relationship_ids"]:
            link = relationships_by_id[reason["relationship_ids"][0]]
            return "children" if link.person_a_id == person.pk else "parents"
        return "partners" if reason["category"] == "partner" else "others"

    biological = {Gender.MALE: 0, Gender.FEMALE: 0}
    biological_count = 0
    for item in relationship_overview:
        by_group: dict[str, list] = {}
        for reason in item["reasons"]:
            by_group.setdefault(group_of(reason), []).append(reason)
        facts = facts_by_id.get(item["person"].pk)
        for group, reasons in by_group.items():
            groups[group].append(
                item
                | {
                    "reasons": reasons,
                    "label": ", ".join(reason["label"] for reason in reasons),
                    "years": life_years_text(facts),
                    "roman_suffix": getattr(facts, "roman_suffix", None) or "",
                    "born": getattr(facts, "birth_sort_date", None)
                    or date.max,
                    "actions": [
                        action
                        for reason in reasons
                        for action in _actions(
                            *(("Upravit vztah", u) for u in reason["edit_urls"]),
                            *(("Archivovat", u) for u in reason["archive_urls"]),
                            *(("Smazat", u) for u in reason["trash_urls"]),
                        )
                    ],
                }
            )
            if group == "parents" and any(
                reason["code"] == "biological_parent" for reason in reasons
            ):
                biological_count += 1
                if item["person"].gender in biological:
                    biological[item["person"].gender] += 1
    groups["parents"].sort(
        key=lambda item: _GENDER_ORDER.get(item["person"].gender, 2)
    )
    groups["children"].sort(key=lambda item: item["born"])

    # Políčka se řídí jen viditelnými rodiči. Skrytý rodič proto vypadá
    # stejně jako nezapsaný.
    def parent_slot(gender: str) -> bool:
        return biological_count < 2 and not biological[gender]

    return {
        "family": groups,
        "family_is_empty": not relationship_overview,
        "family_add_father": add_urls.get("father", "")
        if parent_slot(Gender.MALE)
        else "",
        "family_add_mother": add_urls.get("mother", "")
        if parent_slot(Gender.FEMALE)
        else "",
        "family_add_child": add_urls.get("child", ""),
        "family_add_spouse": add_urls.get("spouse", "")
        if not groups["partners"]
        else "",
        "family_add_sibling": add_urls.get("sibling", ""),
    }


def _attachment_context(request: HttpRequest, person) -> dict[str, object]:
    links = list(
        get_visible_person_attachment_links(person=person, actor=request.user)
    )
    photos = [
        link
        for link in links
        if link.attachment.mime_type.startswith("image/")
    ]
    files = [
        link
        for link in links
        if not link.attachment.mime_type.startswith("image/")
    ]
    return {
        "card_photos": photos[:_PHOTO_LIMIT],
        "card_files": files[:_FILE_LIMIT],
        "card_attachment_count": len(links),
    }


def _is_active(person) -> bool:
    return person.archived_at is None and person.deleted_at is None


def _add_permissions(request: HttpRequest) -> dict[str, bool]:
    """Co smí uživatel k osobě přidat; u skrytých dat nerozlišuje nic."""

    from . import views

    def allowed(permission: str) -> bool:
        return actor_has_permission(
            actor=request.user, permission=permission
        )

    return {
        "person": views._current_actor_with_permission(
            request, "people.add_person"
        )
        is not None,
        "relationship": views._current_actor_with_permission(
            request, "people.add_relationship"
        )
        is not None,
        "event": views._can_write_life_event(
            request, permission="events.add_event"
        ),
        "residence": allowed(RESIDENCE_ADD_PERMISSION),
        "grave_link": allowed(GRAVE_LINK_ADD_PERMISSION),
        "grave_site": allowed(GRAVE_LINK_ADD_PERMISSION)
        and allowed(GRAVE_SITE_ADD_PERMISSION),
        "name": views._current_actor_with_permission(
            request, "people.add_personname"
        )
        is not None,
        "attachment": views._current_actor_can_change_person(request),
        "health": views._current_actor_can_write_health(
            request, permission="health.add_healthrecord"
        ),
    }


def person_can_add(request: HttpRequest, person) -> bool:
    """Má tlačítko „+ Přidat“ co nabídnout?"""

    allowed = _add_permissions(request)
    # Samotné právo zakládat osoby tuto osobu s novou nespojí.
    del allowed["person"]
    return _is_active(person) and any(allowed.values())


def person_add_groups(request: HttpRequest, person) -> list[dict[str, object]]:
    """Povolené a u osoby možné akce přidání, seskupené podle oblasti."""

    from . import views
    from .family_views import FAMILY_TITLES, new_relative_url

    if not _is_active(person):
        return []
    allowed = _add_permissions(request)
    suffix = views._person_browser_query_suffix(views._person_browser(request))

    def action(label: str, name: str, permission: str) -> list[dict[str, str]]:
        if not allowed[permission]:
            return []
        url = reverse(f"people:{name}", args=(person.pk,)) + suffix
        return [{"label": label, "url": url}]

    events = views._life_event_context(
        request, person=person, events=_visible_events(request, person)
    )["life_event_add_actions"]
    family = list(views._relationship_add_actions(request, person=person))
    if allowed["person"]:
        # Nová osoba i výběr z evidence jsou v jednom panelu.
        quick = [
            kind
            for kind in FAMILY_TITLES
            if (
                any(item["code"] == "marriage" for item in events)
                if kind == "spouse"
                else allowed["relationship"]
            )
        ]
        family = [
            *(
                {
                    "label": FAMILY_TITLES[kind],
                    "url": new_relative_url(request, person, kind),
                }
                for kind in quick
            ),
            *(
                item
                for item in family
                if item["kind"] not in ("parent", "child", "sibling")
            ),
        ]
    groups = (
        {"label": "Rodina", "actions": family},
        {
            "label": "Život",
            "actions": [
                *({**item, "url": item["url"] + suffix} for item in events),
                *action("Přidat bydliště", "residence-create", "residence"),
                *action("Přidat nový hrob", "grave-link-create", "grave_site"),
                *action(
                    "Připojit k existujícímu hrobu",
                    "grave-link-picker",
                    "grave_link",
                ),
            ],
        },
        {
            "label": "Ostatní",
            "actions": [
                *action("Přidat jméno", "name-create", "name"),
                *action(
                    "Přidat přílohu",
                    "material-attachment-create",
                    "attachment",
                ),
                *action(
                    "Přidat zdravotní záznam",
                    "health-record-create",
                    "health",
                ),
            ],
        },
    )
    return [group for group in groups if group["actions"]]


def person_card_context(
    request: HttpRequest,
    *,
    person,
    section: str = "",
) -> dict[str, object]:
    """Úplný kontext karty. ``section`` je část, u které se karta otevře."""

    from . import views
    from .family_views import new_relative_url

    subject = {"person": person, "actor": request.user}
    suffix = views._person_browser_query_suffix(views._person_browser(request))
    relationships = views._relationship_context(request, person=person)
    events = _visible_events(request, person)
    life_events = views._life_event_context(
        request, person=person, events=events
    )
    residences = residence_card_context(
        **subject,
        residences=get_visible_person_residences(**subject).filter(
            archived_at__isnull=True
        ),
    )
    graves = grave_link_card_context(
        **subject,
        links=get_visible_person_grave_site_links(**subject).filter(
            archived_at__isnull=True
        ),
    )
    names = views._person_names_context(request, person)
    can_upload = _is_active(person) and (
        views._current_actor_can_change_person(request)
    )
    health_count = len(list_health_records(**subject))

    relationship_urls = {
        action["kind"]: action["url"]
        for action in relationships["relationship_add_actions"]
    }
    marriage_url = next(
        (
            action["url"] + suffix
            for action in life_events["life_event_add_actions"]
            if action["code"] == "marriage"
        ),
        "",
    )
    # Kdo smí zakládat osoby, začíná novou osobou; ostatní výběrem z evidence.
    existing_urls = {
        "father": relationship_urls.get("parent", ""),
        "mother": relationship_urls.get("parent", ""),
        "child": relationship_urls.get("child", ""),
        "sibling": relationship_urls.get("sibling", ""),
        "spouse": marriage_url,
    }
    can_add_person = (
        views._current_actor_with_permission(request, "people.add_person")
        is not None
    )
    add_urls = {
        kind: new_relative_url(request, person, kind)
        if url and can_add_person
        else url
        for kind, url in existing_urls.items()
    }

    return (
        names
        | _family_context(
            request,
            person=person,
            relationship_overview=relationships["relationship_overview"],
            relationships_by_id=relationships["relationships_by_id"],
            add_urls=add_urls,
            facts_by_id={
                item.person.pk: item.facts
                for item in views._person_browser(
                    request
                ).visible_presentations
            },
        )
        | _life_context(
            request,
            person=person,
            residences=residences["residences"],
            graves=graves["grave_site_links"],
            events=events,
            query=suffix.removeprefix("?"),
        )
        | _attachment_context(request, person)
        | {
            "card_section": section,
            "card_health_count": health_count,
            "card_can_upload": can_upload,
        }
    )
