"""Single configuration of person life event types writable from the UI.

The module deliberately imports no models so selectors, services, use cases,
forms, views and URLs can share it without import cycles.
"""

from dataclasses import dataclass

__all__ = (
    "LIFE_EVENT_KINDS",
    "LifeEventKind",
    "get_life_event_kind",
    "get_life_event_kind_by_slug",
    "once_per_person_role_codes",
    "principal_role_code",
)


@dataclass(frozen=True, slots=True)
class LifeEventKind:
    code: str
    role_code: str
    name: str
    action_name: str
    slug: str
    repeatable: bool = False
    title_required: bool = False
    title_label: str = "Název"
    derives_person_facts: bool = False
    # Společná událost dvou hlavních osob (manželů); zakládá se vždy s oběma.
    shared: bool = False

    @property
    def url_name(self) -> str:
        return self.code.replace("_", "-")

    @property
    def saved_message(self) -> str:
        if self.code == "other":
            return "Událost byla uložena."
        return f"Událost {self.name} byla uložena."


LIFE_EVENT_KINDS: tuple[LifeEventKind, ...] = (
    LifeEventKind(
        "birth",
        "born_person",
        "narození",
        "narození",
        "narozeni",
        derives_person_facts=True,
    ),
    LifeEventKind(
        "death",
        "deceased_person",
        "úmrtí",
        "úmrtí",
        "umrti",
        derives_person_facts=True,
    ),
    LifeEventKind("baptism", "baptized_person", "křest", "křest", "krest"),
    LifeEventKind(
        "marriage",
        "spouse",
        "sňatek",
        "sňatek",
        "snatek",
        repeatable=True,
        shared=True,
    ),
    LifeEventKind(
        "divorce",
        "spouse",
        "rozvod",
        "rozvod",
        "rozvod",
        repeatable=True,
        shared=True,
    ),
    LifeEventKind(
        "funeral", "deceased_person", "pohřeb", "pohřeb", "pohreb"
    ),
    LifeEventKind(
        "education",
        "subject",
        "vzdělání",
        "vzdělání",
        "vzdelani",
        repeatable=True,
        title_required=True,
        title_label="Škola nebo obor",
    ),
    LifeEventKind(
        "graduation",
        "subject",
        "absolvování",
        "absolvování",
        "absolvovani",
        repeatable=True,
        title_required=True,
        title_label="Škola nebo titul",
    ),
    LifeEventKind(
        "military_service",
        "subject",
        "vojenská služba",
        "vojenskou službu",
        "vojenska-sluzba",
        repeatable=True,
        title_required=True,
        title_label="Útvar nebo označení služby",
    ),
    LifeEventKind(
        "employment",
        "subject",
        "zaměstnání",
        "zaměstnání",
        "zamestnani",
        repeatable=True,
        title_required=True,
        title_label="Zaměstnavatel nebo pozice",
    ),
    LifeEventKind(
        "other",
        "subject",
        "jiná událost",
        "jinou událost",
        "jina-udalost",
        repeatable=True,
        title_required=True,
        title_label="Název události",
    ),
)

_BY_CODE = {kind.code: kind for kind in LIFE_EVENT_KINDS}
_BY_SLUG = {kind.slug: kind for kind in LIFE_EVENT_KINDS}


def get_life_event_kind(code: str) -> LifeEventKind | None:
    return _BY_CODE.get(code)


def get_life_event_kind_by_slug(slug: str) -> LifeEventKind | None:
    return _BY_SLUG.get(slug)


def principal_role_code(event_type_code: str) -> str:
    """Role hlavní osoby; typy bez zápisu v UI používají ``subject``."""

    kind = _BY_CODE.get(event_type_code)
    return kind.role_code if kind is not None else "subject"


def once_per_person_role_codes() -> dict[str, str]:
    """Event type code -> role code for types allowed once per person."""

    return {
        kind.code: kind.role_code
        for kind in LIFE_EVENT_KINDS
        if not kind.repeatable
    }
