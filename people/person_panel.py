"""Boční panel pro přidání, úpravy a potvrzení na kartě osoby.

O tom, kam odpověď patří, rozhoduje server: odkazy a formuláře míří dál na
``#person-detail`` a panel si cíl změní hlavičkou ``HX-Retarget``. Přímé
otevření adresy a prohlížeč bez JavaScriptu dostanou celou stránku s kartou
a otevřeným panelem.
"""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

__all__ = ("is_panel", "person_add", "render_panel")

ADD_TEMPLATE = "people/partials/person_add.html"
_PANELS = frozenset(
    f"people/partials/{name}.html"
    for name in (
        "family_new_person",
        "grave_site_picker",
        "grave_site_restricted",
        "health_record_archive_confirm",
        "health_record_form",
        "health_record_restore_confirm",
        "health_record_soft_delete_confirm",
        "person_add",
        "person_create_form",
        "person_divorce_unavailable",
        "person_event_archive_confirm",
        "person_event_participant_form",
        "person_event_participant_remove",
        "person_event_restore_confirm",
        "person_event_trash_confirm",
        "person_form",
        "person_life_event_form",
        "person_material_form",
        "person_name_archive_confirm",
        "person_name_form",
        "person_name_restore_confirm",
        "person_relationship_archive_confirm",
        "person_relationship_form",
        "person_relationship_restore_confirm",
        "person_relationship_trash_confirm",
        "place_record_confirm",
        "place_record_form",
    )
)
# Cíle, jejichž odpověď patří do panelu. Dotaz, který mění jen část panelu
# (hledání hrobu), si svůj cíl ponechá.
_REDIRECTED_TARGETS = ("", "person-detail", "person-panel")


def is_panel(template_name: str) -> bool:
    return template_name in _PANELS


def render_panel(
    request: HttpRequest,
    template_name: str,
    context: dict[str, object],
    *,
    page_template: str = "",
) -> HttpResponse:
    """Panel samotný přes HTMX, jinak celá stránka s otevřeným panelem."""

    if request.headers.get("HX-Request") == "true":
        response = render(request, template_name, context)
        if request.headers.get("HX-Target", "") in _REDIRECTED_TARGETS:
            response["HX-Retarget"] = "#person-panel"
            response["HX-Reswap"] = "innerHTML"
        return response
    return render(
        request,
        "people/person_shell.html",
        context
        | {
            "person_content_template": page_template,
            "person_panel_template": template_name,
        },
    )


@require_GET
def person_add(request: HttpRequest, person_id: int) -> HttpResponse:
    """Výběr, co k osobě přidat; nabízí jen povolené a možné akce."""

    from .person_card import person_add_groups
    from .views import _render_person_content, _visible_person_page

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=ADD_TEMPLATE,
        context={
            "person_add_groups": person_add_groups(
                request, presentation.person
            )
        },
    )
