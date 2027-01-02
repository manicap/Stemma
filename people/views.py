from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.core.exceptions import (
    ObjectDoesNotExist,
    PermissionDenied,
    ValidationError,
)
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_http_methods

from common.choices import AccessLevel, DatePrecision
from common.date_fields import DATE_PART_FIELDS, DATE_TEXT_FIELD
from common.permissions import (
    can_trash_item,
    can_view_all_trash,
)
from events.forms import (
    EventArchiveForm,
    EventRestoreForm,
    EventTrashForm,
    PersonLifeEventForm,
)
from events.models import Event, EventParticipant, EventType
from events.life_events import (
    LIFE_EVENT_KINDS,
    get_life_event_kind,
    principal_role_code,
)
from events.participant_use_cases import get_offered_participant_roles
from events.selectors import (
    get_archived_person_events,
    get_visible_event_participants,
    get_visible_person_event,
    get_visible_person_events,
    get_visible_person_life_event,
)
from events.services import EventInput
from events.use_cases import (
    archive_person_life_event,
    get_person_life_event_for_restore,
    get_person_life_event_for_trash,
    restore_person_life_event,
    create_person_life_event,
    get_person_life_event_for_update,
    trash_person_life_event,
    update_person_life_event,
)
from health.forms import (
    HealthRecordArchiveForm,
    HealthRecordForm,
    HealthRecordRestoreForm,
    HealthRecordSoftDeleteForm,
)
from health.models import HealthRecord
from health.permissions import can_view_health_record_access
from health.services import HealthRecordInput
from health.use_cases import (
    archive_health_record,
    create_health_record,
    get_archived_health_record_for_management,
    get_health_record_detail,
    list_archived_health_records,
    list_health_record_attachments,
    list_health_record_sources,
    list_health_records,
    restore_archived_health_record,
    soft_delete_health_record,
    update_health_record,
)
from materials.forms import PersonAttachmentUploadForm
from materials.selectors import get_visible_person_attachment_links
from materials.upload_services import (
    AttachmentUploadInput,
    upload_person_attachment,
)
from places.models import Place
from places.place_selectors import get_visible_access_levels
from places.selectors import (
    get_visible_person_grave_site_links,
    get_visible_person_residences,
)

from .derived_selectors import (
    PersonPresentation,
)
from .event_labels import annotate_event_labels, event_year_text
from .identity import person_identity_label, person_identity_suffix
from .forms import PersonCreateForm, PersonForm, PersonRelationshipForm
from .name_selectors import get_visible_person_names
from .models import Person, Relationship, RelationshipType
from .pdf_exports import build_person_pdf, get_person_pdf_export
from .place_record_cards import (
    archived_record_count,
    archived_record_sections,
    grave_link_card_context,
    residence_card_context,
)
from .archive_selectors import (
    get_archived_person_relationship,
    get_archived_person_relationships,
)
from .selectors import (
    get_relationship_kind_label,
    get_visible_person,
    get_visible_relationship_overview,
)
from .search_selectors import (
    DEFAULT_PERSON_SORT,
    PERSON_SORT_CHOICES,
    PersonBrowserResult,
    get_visible_person_browser,
)
from .services import (
    BasicPersonInput,
    PersonInput,
    create_person,
    update_person_basic,
)
from .use_cases import (
    PERSON_RELATIONSHIP_KINDS,
    PERSON_RELATIONSHIP_TYPE_CODES,
    RelationshipDetailsInput,
    archive_person_relationship,
    create_person_relationship,
    get_person_relationship_for_restore,
    get_person_relationship_for_trash,
    get_person_relationship_for_update,
    get_switchable_type_codes,
    restore_person_relationship,
    trash_person_relationship,
    update_person_relationship,
)


def _current_actor_with_permission(
    request: HttpRequest,
    permission: str,
) -> AbstractBaseUser | None:
    """Return a fresh active actor only while the permission still exists."""

    actor = request.user
    if not actor.is_authenticated or actor.pk is None:
        return None
    user_model = get_user_model()
    try:
        current_actor = user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist:
        return None
    if not current_actor.is_active or not current_actor.has_perm(permission):
        return None
    return current_actor


def _shell_context(
    request: HttpRequest,
    *,
    selected_person: Person | None = None,
    presentations: tuple[PersonPresentation, ...] | None = None,
) -> dict[str, object]:
    browser = _person_browser(request)
    if presentations is None:
        presentations = browser.presentations
    facts_by_person_id = {
        presentation.person.pk: presentation.facts
        for presentation in browser.visible_presentations
    }
    return {
        "person_presentations": presentations,
        "person_suggestions": browser.suggestions,
        "person_categories": browser.categories,
        "person_search_query": browser.query,
        "person_category_id": browser.category_id,
        "person_sort": browser.sort,
        "person_sort_choices": PERSON_SORT_CHOICES,
        "person_browser_query": _person_browser_query(browser),
        "person_browser_query_suffix": _person_browser_query_suffix(browser),
        "selected_person": selected_person,
        # Volá šablona jen tam, kde se vykresluje hlavička osoby.
        "person_archive_count": (
            (lambda: _person_archive_count(request, selected_person))
            if selected_person is not None
            else None
        ),
        "can_add_person": (
            _current_actor_with_permission(request, "people.add_person")
            is not None
        ),
        "selected_facts": (
            facts_by_person_id.get(selected_person.pk)
            if selected_person is not None
            else None
        ),
    }


def _person_archive_count(
    request: HttpRequest,
    person: Person,
) -> int | None:
    """Počet viditelných archivovaných položek; ``None`` bez přístupu."""

    counts = []
    try:
        counts.append(
            get_archived_person_events(
                person=person,
                actor=request.user,
            ).count()
        )
    except (PermissionDenied, Person.DoesNotExist):
        pass
    try:
        counts.append(
            len(
                get_archived_person_relationships(
                    person=person,
                    actor=request.user,
                )
            )
        )
    except (PermissionDenied, Person.DoesNotExist):
        pass
    record_count = archived_record_count(person=person, actor=request.user)
    if record_count is not None:
        counts.append(record_count)
    return sum(counts) if counts else None


def _archive_return_url(request: HttpRequest, person_id: int) -> str | None:
    """Souhrnný archiv, pokud odtud akce přišla.

    Jediný povolený cíl návratu je souhrnný archiv téže osoby (přesná shoda),
    takže parametr ``next`` nemůže přesměrovat jinam.
    """

    allowed = reverse("people:archive", args=(person_id,))
    requested = request.POST.get("next") or request.GET.get("next")
    return allowed if requested == allowed else None


def _archive_item_query_suffix(
    request: HttpRequest,
    *,
    return_url: str | None = None,
) -> str:
    query = _person_browser_query(_person_browser(request))
    if return_url:
        parts = [query] if query else []
        parts.append(urlencode({"next": return_url}))
        query = "&".join(parts)
    return f"?{query}" if query else ""


def _counterpart_option_label(item) -> str:
    """Text volby protistrany: jméno, římské pořadí a viditelný rok narození."""

    return person_identity_label(str(item.person), item.facts)


def _identity_suffixes(request: HttpRequest) -> dict[int, str]:
    """Identifikační přípony viditelných osob z jednoho actor-aware zdroje."""

    return {
        item.person.pk: person_identity_suffix(item.facts)
        for item in _person_browser(request).visible_presentations
    }


def _person_browser(request: HttpRequest) -> PersonBrowserResult:
    cached = getattr(request, "_stemma_person_browser", None)
    if cached is None:
        cached = get_visible_person_browser(
            actor=request.user,
            query=request.GET.get("q", ""),
            category=request.GET.get("category", ""),
            sort=request.GET.get("sort", DEFAULT_PERSON_SORT),
        )
        request._stemma_person_browser = cached
    return cached


def _person_browser_query(browser: PersonBrowserResult) -> str:
    values = {}
    if browser.query:
        values["q"] = browser.query
    if browser.category_id is not None:
        values["category"] = str(browser.category_id)
    if browser.sort != DEFAULT_PERSON_SORT:
        values["sort"] = browser.sort
    return urlencode(values)


def _person_browser_query_suffix(browser: PersonBrowserResult) -> str:
    query = _person_browser_query(browser)
    return f"?{query}" if query else ""


def _visible_person_page(
    request: HttpRequest,
    person_id: int,
) -> tuple[tuple[PersonPresentation, ...], PersonPresentation]:
    browser = _person_browser(request)
    presentation = next(
        (
            item
            for item in browser.visible_presentations
            if item.person.pk == person_id
        ),
        None,
    )
    if presentation is None:
        raise Http404("Osoba nebyla nalezena.")
    return browser.presentations, presentation


_OVERVIEW_TEMPLATES = frozenset(
    {
        "people/partials/person_detail.html",
        "people/partials/person_create_success.html",
        "people/partials/person_update_success.html",
    }
)


def _render_person_content(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    template_name: str,
    context: dict[str, object] | None = None,
) -> HttpResponse:
    content_context = _shell_context(
        request,
        selected_person=presentation.person,
        presentations=presentations,
    ) | {
        "selected_person": presentation.person,
        "selected_facts": presentation.facts,
    }
    if template_name in _OVERVIEW_TEMPLATES:
        content_context.update(
            _person_names_context(request, presentation.person)
        )
    if context is not None:
        content_context.update(context)
    if request.headers.get("HX-Request") == "true":
        return render(request, template_name, content_context)
    return render(
        request,
        "people/person_shell.html",
        content_context
        | {"person_content_template": template_name},
    )


@require_GET
def person_index(request: HttpRequest) -> HttpResponse:
    """Zobraz hlavní obrazovku se seznamem skutečných osob."""

    if request.headers.get("HX-Request") == "true":
        return render(request, "people/partials/person_empty.html")
    return render(
        request,
        "people/person_shell.html",
        _shell_context(request),
    )


@require_GET
def person_search_results(request: HttpRequest) -> HttpResponse:
    """Return the authorized HTMX list and autocomplete suggestions."""

    return render(
        request,
        "people/partials/person_browser_results.html",
        _shell_context(request),
    )


@require_GET
def person_detail(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz bezpečně autorizovaný detail osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_detail.html",
        context={"active_person_tab": "overview"},
    )


def _person_names_context(
    request: HttpRequest,
    person: Person,
) -> dict[str, object]:
    """Další jména pro Přehled; počet dotazů nezávisí na počtu jmen."""

    can_change = (
        _current_actor_with_permission(request, "people.change_personname")
        is not None
    )
    return {
        "person_names": get_visible_person_names(
            person=person,
            actor=request.user,
        ),
        "can_add_person_name": (
            _current_actor_with_permission(request, "people.add_personname")
            is not None
        ),
        "can_change_person_name": can_change,
    }


@require_GET
def person_pdf_export(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Return one actor-aware person profile as a printable A4 PDF."""

    try:
        export = get_person_pdf_export(
            person_id=person_id,
            actor=request.user,
        )
    except (Person.DoesNotExist, PermissionDenied):
        raise Http404("Osoba nebyla nalezena.") from None

    filename_base = slugify(export.display_name) or "osoba"
    response = HttpResponse(
        build_person_pdf(export),
        content_type="application/pdf",
    )
    response["Content-Disposition"] = (
        f'inline; filename="{filename_base}.pdf"'
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
def person_relationships(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz bezpečný přehled a povolené akce vztahů osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_relationships(
        request,
        presentations=presentations,
        presentation=presentation,
    )


_RELATIONSHIP_ADD_LABELS = {
    "parent": "Přidat rodiče",
    "child": "Přidat dítě",
    "partner": "Přidat partnera",
    "guardian": "Přidat poručníka / svěřence",
    "sibling": "Přidat sourozence",
    "friend": "Přidat rodinného přítele",
    "other": "Přidat jinou vazbu",
}
_RELATIONSHIP_FORM_TITLES = {
    "parent": "Přidat rodiče",
    "child": "Přidat dítě",
    "partner": "Přidat partnera nebo partnerku",
    "guardian": "Přidat poručníka nebo svěřence",
    "sibling": "Přidat sourozence",
    "friend": "Přidat rodinného přítele nebo přítelkyni",
    "other": "Přidat jinou vazbu",
}
# Typy, u kterých karta ukazuje vyplněné období.
_RELATIONSHIP_PERIOD_CODES = frozenset(
    {"guardian", "step_sibling", "social_sibling", "family_friend", "other"}
)


def _relationship_context(
    request: HttpRequest,
    *,
    person: Person,
) -> dict[str, object]:
    relationship_overview = get_visible_relationship_overview(
        person=person,
        actor=request.user,
    )
    query_suffix = _person_browser_query_suffix(_person_browser(request))
    detail_person_ids = {
        item.person.pk
        for item in _person_browser(request).visible_presentations
    }
    active_person = (
        person.archived_at is None and person.deleted_at is None
    )
    can_add = active_person and (
        _current_actor_with_permission(request, "people.add_relationship")
        is not None
    )
    can_change = active_person and (
        _current_actor_with_permission(
            request,
            "people.change_relationship",
        )
        is not None
    )
    identity_suffixes = _identity_suffixes(request)
    trash_admin = can_view_all_trash(actor=request.user)
    # Jeden dotaz pro autory i období všech zobrazených vazeb.
    relationships_by_id = Relationship.objects.in_bulk(
        [
            relationship_id
            for item in relationship_overview
            for reason in item.reasons
            for relationship_id in reason.relationship_ids
        ]
    )
    relationship_presentations = []
    for item in relationship_overview:
        editable = (
            can_change
            and item.person.archived_at is None
            and item.person.deleted_at is None
        )
        manageable = lambda reason: (  # noqa: E731
            editable
            and not reason.is_derived
            and reason.relationship_code in PERSON_RELATIONSHIP_TYPE_CODES
        )
        reasons = tuple(
            {
                "label": reason.label,
                "events": tuple(
                    {
                        "label": " ".join(
                            filter(
                                None,
                                (event.event_type.name, event_year_text(event)),
                            )
                        ),
                        "url": reverse(
                            "people:event-detail",
                            args=(person.pk, event.pk),
                        )
                        + query_suffix,
                    }
                    for event in reason.events
                ),
                "periods": tuple(
                    relationship
                    for relationship in (
                        relationships_by_id[relationship_id]
                        for relationship_id in reason.relationship_ids
                    )
                    if relationship.date_precision != DatePrecision.UNKNOWN
                    or relationship.original_date_text
                )
                if reason.relationship_code in _RELATIONSHIP_PERIOD_CODES
                else (),
                # U jiné vazby teprve poznámka říká, co znamená.
                "notes": tuple(
                    relationships_by_id[relationship_id].note
                    for relationship_id in reason.relationship_ids
                    if relationships_by_id[relationship_id].note
                )
                if reason.relationship_code == "other"
                else (),
                "archive_urls": tuple(
                    reverse(
                        "people:relationship-archive",
                        args=(person.pk, relationship_id),
                    )
                    + query_suffix
                    for relationship_id in reason.relationship_ids
                )
                if manageable(reason)
                else (),
                "trash_urls": tuple(
                    reverse(
                        "people:relationship-trash",
                        args=(person.pk, relationship_id),
                    )
                    + query_suffix
                    for relationship_id in reason.relationship_ids
                    if can_trash_item(
                        actor=request.user,
                        created_by_id=relationships_by_id[
                            relationship_id
                        ].created_by_id,
                        is_trash_admin=trash_admin,
                    )
                )
                if manageable(reason)
                else (),
                "edit_urls": tuple(
                    reverse(
                        "people:relationship-edit",
                        args=(person.pk, relationship_id),
                    )
                    + query_suffix
                    for relationship_id in reason.relationship_ids
                )
                if (
                    editable
                    and not reason.is_derived
                    and reason.relationship_code
                    in PERSON_RELATIONSHIP_TYPE_CODES
                )
                else (),
            }
            for reason in item.reasons
        )
        relationship_presentations.append(
            {
                "person": item.person,
                "identity_suffix": identity_suffixes.get(item.person.pk, ""),
                "reasons": reasons,
                "detail_url": (
                    reverse("people:detail", args=(item.person.pk,))
                    + query_suffix
                    if item.person.pk in detail_person_ids
                    else None
                ),
            }
        )
    archived_relationship_count = None
    if can_change:
        archived_relationship_count = len(
            get_archived_person_relationships(
                person=person,
                actor=request.user,
            )
        )
    return {
        "active_person_tab": "relationships",
        "archived_relationship_count": archived_relationship_count,
        "relationship_overview": tuple(relationship_presentations),
        "relationship_add_actions": tuple(
            {
                "label": label,
                "url": reverse(
                    f"people:relationship-create-{kind}",
                    args=(person.pk,),
                )
                + query_suffix,
            }
            for kind, label in _RELATIONSHIP_ADD_LABELS.items()
        )
        if can_add
        else (),
    }


def _render_person_relationships(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    saved: bool = False,
    message: str | None = None,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_relationships.html",
        context=_relationship_context(request, person=presentation.person)
        | {"relationship_saved": saved, "relationship_message": message},
    )


def _relationship_details_from_form(
    form: PersonRelationshipForm,
) -> RelationshipDetailsInput:
    values = form.cleaned_data
    return RelationshipDetailsInput(
        note=values["note"],
        access_level=values["access_level"],
        verification_status=values["verification_status"],
        date_precision=values["date_precision"],
        date_qualifier=values["date_qualifier"],
        start_year=values["start_year"],
        start_month=values["start_month"],
        start_day=values["start_day"],
        end_year=values.get("end_year"),
        end_month=values.get("end_month"),
        end_day=values.get("end_day"),
        original_date_text=values["original_date_text"],
        date_note=values["date_note"],
    )


def _system_relationship_types_or_404(
    codes: tuple[str, ...],
) -> tuple[RelationshipType, ...]:
    types = tuple(
        RelationshipType.objects.filter(code__in=codes, is_system=True)
        .order_by("sort_order")
    )
    if not types or types[0].code != codes[0]:
        raise Http404("Typ vztahu nebyl nalezen.")
    return types


def _render_relationship_form(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    form: PersonRelationshipForm,
    form_title: str,
    form_url: str,
    counterpart: Person | None = None,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_relationship_form.html",
        context={
            "active_person_tab": "relationships",
            "relationship_form": form,
            "relationship_form_title": form_title,
            "relationship_form_url": (
                form_url
                + _person_browser_query_suffix(_person_browser(request))
            ),
            "relationship_counterpart": counterpart,
            "relationship_counterpart_suffix": (
                _identity_suffixes(request).get(counterpart.pk, "")
                if counterpart is not None
                else ""
            ),
            "form_submitted": request.method == "POST",
        },
    )


def _relationship_saved_response(
    request: HttpRequest,
    *,
    person_id: int,
) -> HttpResponse:
    presentations, presentation = _refreshed_person_page(
        request,
        person_id=person_id,
    )
    target_url = reverse(
        "people:relationships",
        args=(person_id,),
    ) + _person_browser_query_suffix(_person_browser(request))
    if request.headers.get("HX-Request") == "true":
        response = _render_person_relationships(
            request,
            presentations=presentations,
            presentation=presentation,
            saved=True,
        )
        response["HX-Push-Url"] = target_url
        return response
    messages.success(request, "Vztah byl uložen.")
    return redirect(target_url)


@require_http_methods(["GET", "POST"])
def person_relationship_create(
    request: HttpRequest,
    person_id: int,
    kind: str,
) -> HttpResponse:
    """Vytvoř vazbu jednoho z druhů nabízených na kartě Vztahy."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    if (
        _current_actor_with_permission(request, "people.add_relationship")
        is None
    ):
        raise PermissionDenied("K vytvoření vztahu nemáte oprávnění.")
    if kind not in PERSON_RELATIONSHIP_KINDS:
        raise Http404("Typ vztahu nebyl nalezen.")
    if person.archived_at is not None or person.deleted_at is not None:
        raise Http404("Osoba nebyla nalezena.")
    types = _system_relationship_types_or_404(PERSON_RELATIONSHIP_KINDS[kind])
    counterpart_items = tuple(
        item
        for item in _person_browser(request).visible_presentations
        if item.person.pk != person.pk
    )
    form = PersonRelationshipForm(
        request.POST or None,
        instance=Relationship(relationship_type=types[0]),
        actor=request.user,
        kind=kind,
        types=types,
        counterpart_ids=tuple(item.person.pk for item in counterpart_items),
        counterpart_labels={
            item.person.pk: _counterpart_option_label(item)
            for item in counterpart_items
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            create_person_relationship(
                person=person,
                # u poručenství určuje druh až zvolený směr
                kind=form.cleaned_data.get("direction") or kind,
                relationship_type_code=form.cleaned_data.get(
                    "relationship_type_code"
                )
                or None,
                counterpart=form.cleaned_data["counterpart"],
                data=_relationship_details_from_form(form),
                actor=request.user,
            )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _relationship_saved_response(request, person_id=person_id)
    return _render_relationship_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        form_title=_RELATIONSHIP_FORM_TITLES[kind],
        form_url=reverse(
            f"people:relationship-create-{kind}",
            args=(person_id,),
        ),
    )


def _counterpart_of(relationship: Relationship, person_id: int) -> Person:
    return (
        relationship.person_b
        if relationship.person_a_id == person_id
        else relationship.person_a
    )


def _archived_relationship_entries(
    request: HttpRequest,
    *,
    person: Person,
    item_query_suffix: str,
) -> list[dict[str, object]]:
    query_suffix = _person_browser_query_suffix(_person_browser(request))
    detail_person_ids = {
        item.person.pk
        for item in _person_browser(request).visible_presentations
    }
    identity_suffixes = _identity_suffixes(request)
    trash_admin = can_view_all_trash(actor=request.user)
    return [
        {
            "item": item,
            "can_trash": can_trash_item(
                actor=request.user,
                created_by_id=item.relationship.created_by_id,
                is_trash_admin=trash_admin,
            ),
            "identity_suffix": identity_suffixes.get(item.counterpart.pk, ""),
            "restore_url": reverse(
                "people:relationship-restore",
                args=(person.pk, item.relationship.pk),
            )
            + item_query_suffix,
            "trash_url": reverse(
                "people:relationship-trash",
                args=(person.pk, item.relationship.pk),
            )
            + item_query_suffix,
            "detail_url": (
                reverse("people:detail", args=(item.counterpart.pk,))
                + query_suffix
                if item.counterpart.pk in detail_person_ids
                else None
            ),
        }
        for item in get_archived_person_relationships(
            person=person,
            actor=request.user,
        )
    ]


def _render_relationship_archive(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    message: str | None = None,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_relationship_archive.html",
        context={
            "active_person_tab": "relationships",
            "archived_relationships": _archived_relationship_entries(
                request,
                person=presentation.person,
                item_query_suffix=_archive_item_query_suffix(request),
            ),
            "relationship_archive_message": message,
        },
    )


@require_GET
def person_relationship_archive_list(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz archiv vztahů osoby jen pro oprávněného správce."""

    presentations, presentation = _visible_person_page(request, person_id)
    try:
        return _render_relationship_archive(
            request,
            presentations=presentations,
            presentation=presentation,
        )
    except (PermissionDenied, Person.DoesNotExist) as exc:
        raise Http404("Archiv nebyl nalezen.") from exc


def _relationship_lifecycle_done(
    request: HttpRequest,
    *,
    person_id: int,
    message: str,
    to_archive: bool,
) -> HttpResponse:
    return_url = _archive_return_url(request, person_id)
    if return_url:
        return _archive_action_done(
            request,
            person_id=person_id,
            message=message,
            return_url=return_url,
        )
    presentations, presentation = _refreshed_person_page(
        request,
        person_id=person_id,
    )
    target = reverse(
        "people:relationship-archive-list"
        if to_archive
        else "people:relationships",
        args=(person_id,),
    ) + _person_browser_query_suffix(_person_browser(request))
    if request.headers.get("HX-Request") == "true":
        if to_archive:
            response = _render_relationship_archive(
                request,
                presentations=presentations,
                presentation=presentation,
                message=message,
            )
        else:
            response = _render_person_relationships(
                request,
                presentations=presentations,
                presentation=presentation,
                message=message,
            )
        response["HX-Push-Url"] = target
        return response
    messages.success(request, message)
    return redirect(target)


def _render_relationship_lifecycle_confirmation(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    relationship: Relationship,
    form: EventArchiveForm | EventRestoreForm | EventTrashForm,
    mode: str,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    person_id = presentation.person.pk
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name={
            "archive": "people/partials/person_relationship_archive_confirm.html",
            "trash": "people/partials/person_relationship_trash_confirm.html",
            "restore": "people/partials/person_relationship_restore_confirm.html",
        }[mode],
        context={
            "active_person_tab": "relationships",
            "selected_relationship": relationship,
            "relationship_counterpart": _counterpart_of(
                relationship,
                person_id,
            ),
            "relationship_counterpart_suffix": _identity_suffixes(
                request
            ).get(_counterpart_of(relationship, person_id).pk, ""),
            "relationship_kind_label": get_relationship_kind_label(
                relationship,
                person_id=person_id,
            ),
            "relationship_is_parent": (
                relationship.relationship_type.code == "biological_parent"
            ),
            "relationship_lifecycle_form": form,
            "archive_return_url": _archive_return_url(request, person_id),
        },
    )


@require_http_methods(["GET", "POST"])
def person_relationship_archive(
    request: HttpRequest,
    person_id: int,
    relationship_id: int,
) -> HttpResponse:
    """Potvrď a proveď archivaci aktivní vazby (u obou osob)."""

    presentations, presentation = _visible_person_page(request, person_id)
    if (
        _current_actor_with_permission(request, "people.change_relationship")
        is None
    ):
        raise PermissionDenied("K archivaci vztahu nemáte oprávnění.")
    try:
        relationship = get_person_relationship_for_update(
            person=presentation.person,
            relationship=Relationship(pk=relationship_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
        raise Http404("Vztah nebyl nalezen.") from exc
    form = EventArchiveForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            archive_person_relationship(
                person=presentation.person,
                relationship=relationship,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
            raise Http404("Vztah nebyl nalezen.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _relationship_lifecycle_done(
                request,
                person_id=person_id,
                message="Vztah byl archivován.",
                to_archive=False,
            )
    return _render_relationship_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        relationship=relationship,
        form=form,
        mode="archive",
    )


@require_http_methods(["GET", "POST"])
def person_relationship_restore(
    request: HttpRequest,
    person_id: int,
    relationship_id: int,
) -> HttpResponse:
    """Potvrď a proveď obnovu archivované vazby."""

    presentations, presentation = _visible_person_page(request, person_id)
    if (
        _current_actor_with_permission(request, "people.change_relationship")
        is None
    ):
        raise Http404("Vztah nebyl nalezen.")
    try:
        relationship = get_person_relationship_for_restore(
            person=presentation.person,
            relationship=Relationship(pk=relationship_id),
            actor=request.user,
        )
        get_archived_person_relationship(
            person=presentation.person,
            actor=request.user,
            relationship_id=relationship_id,
        )
    except (
        Person.DoesNotExist,
        Relationship.DoesNotExist,
        PermissionDenied,
    ) as exc:
        raise Http404("Vztah nebyl nalezen.") from exc
    form = EventRestoreForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            restore_person_relationship(
                person=presentation.person,
                relationship=relationship,
                actor=request.user,
            )
        except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
            raise Http404("Vztah nebyl nalezen.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _relationship_lifecycle_done(
                request,
                person_id=person_id,
                message="Vztah byl obnoven.",
                to_archive=True,
            )
    return _render_relationship_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        relationship=relationship,
        form=form,
        mode="restore",
    )


@require_http_methods(["GET", "POST"])
def person_relationship_trash(
    request: HttpRequest,
    person_id: int,
    relationship_id: int,
) -> HttpResponse:
    """Potvrď a proveď přesun vazby (aktivní i archivované) do koše."""

    presentations, presentation = _visible_person_page(request, person_id)
    if (
        _current_actor_with_permission(request, "people.change_relationship")
        is None
    ):
        raise PermissionDenied("Ke smazání vztahu nemáte oprávnění.")
    try:
        relationship = get_person_relationship_for_trash(
            person=presentation.person,
            relationship=Relationship(pk=relationship_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
        raise Http404("Vztah nebyl nalezen.") from exc
    form = EventTrashForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            trash_person_relationship(
                person=presentation.person,
                relationship=relationship,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
            raise Http404("Vztah nebyl nalezen.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _relationship_lifecycle_done(
                request,
                person_id=person_id,
                message="Vztah byl přesunut do koše.",
                to_archive=relationship.archived_at is not None,
            )
    return _render_relationship_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        relationship=relationship,
        form=form,
        mode="trash",
    )


@require_http_methods(["GET", "POST"])
def person_relationship_edit(
    request: HttpRequest,
    person_id: int,
    relationship_id: int,
) -> HttpResponse:
    """Uprav údaje vazby; účastníci se nemění, typ jen v rámci své skupiny."""

    presentations, presentation = _visible_person_page(request, person_id)
    if (
        _current_actor_with_permission(request, "people.change_relationship")
        is None
    ):
        raise PermissionDenied("K úpravě vztahu nemáte oprávnění.")
    try:
        relationship = get_person_relationship_for_update(
            person=presentation.person,
            relationship=Relationship(pk=relationship_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
        raise Http404("Vztah nebyl nalezen.") from exc
    counterpart = (
        relationship.person_b
        if relationship.person_a_id == person_id
        else relationship.person_a
    )
    switchable_codes = get_switchable_type_codes(
        relationship.relationship_type.code
    )
    form = PersonRelationshipForm(
        request.POST or None,
        instance=relationship,
        actor=request.user,
        types=_system_relationship_types_or_404(switchable_codes)
        if switchable_codes
        else (),
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_person_relationship(
                relationship_type_code=form.cleaned_data.get(
                    "relationship_type_code"
                )
                or None,
                person=presentation.person,
                relationship=relationship,
                data=_relationship_details_from_form(form),
                actor=request.user,
            )
        except (Person.DoesNotExist, Relationship.DoesNotExist) as exc:
            raise Http404("Vztah nebyl nalezen.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _relationship_saved_response(request, person_id=person_id)
    return _render_relationship_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        form_title="Upravit vztah",
        form_url=reverse(
            "people:relationship-edit",
            args=(person_id, relationship_id),
        ),
        counterpart=counterpart,
    )


@require_GET
def person_events(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz bezpečný přehled a povolené akce událostí osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_events(
        request,
        presentations=presentations,
        presentation=presentation,
    )


def _with_identity(request: HttpRequest, participants) -> list:
    suffixes = _identity_suffixes(request)
    for participant in participants:
        participant.identity_suffix = suffixes.get(participant.person_id, "")
    return participants


@require_GET
def person_event_detail(
    request: HttpRequest,
    person_id: int,
    event_id: int,
) -> HttpResponse:
    """Zobraz detail jedné události pod osobou."""

    return _render_event_detail(
        request, person_id=person_id, event_id=event_id
    )


def _with_participant_actions(
    request: HttpRequest,
    *,
    person: Person,
    event: Event,
    participants: list[EventParticipant],
) -> list[EventParticipant]:
    """Akce správy účastníků tam, kde smí actor událost upravit."""

    if not event.life_edit_url:
        return participants
    principal_code = principal_role_code(event.event_type.code)
    offered = set(
        get_offered_participant_roles(event).values_list("pk", flat=True)
    )
    event.participant_add_url = reverse(
        "people:event-participant-add", args=(person.pk, event.pk)
    )
    for participant in participants:
        if participant.role.code == principal_code:
            continue
        args = (person.pk, event.pk, participant.pk)
        participant.remove_url = reverse(
            "people:event-participant-remove", args=args
        )
        if participant.role_id in offered:
            participant.edit_url = reverse(
                "people:event-participant-edit", args=args
            )
    return participants


def _render_event_detail(
    request: HttpRequest,
    *,
    person_id: int,
    event_id: int,
    message: str | None = None,
) -> HttpResponse:
    presentations, presentation = _visible_person_page(request, person_id)
    try:
        event = get_visible_person_event(
            person=presentation.person,
            actor=request.user,
            event_id=event_id,
        )
    except Event.DoesNotExist as exc:
        raise Http404("Událost nebyla nalezena.") from exc
    context = _life_event_context(
        request,
        person=presentation.person,
        events=[event],
    )
    participants = _with_participant_actions(
        request,
        person=presentation.person,
        event=event,
        participants=_with_identity(
            request,
            get_visible_event_participants(event=event, actor=request.user),
        ),
    )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_event_detail.html",
        context=context
        | {
            "selected_event": event,
            "event_participants": participants,
            "event_detail_message": message,
        },
    )


def _events_with_unavailable_participants(
    event_ids: list[int],
    levels: tuple[str, ...],
) -> set[int]:
    """Události se skrytým, archivovaným nebo smazaným účastníkem (1 dotaz)."""

    return set(
        EventParticipant.objects.filter(event_id__in=event_ids)
        .filter(
            ~Q(person__access_level__in=levels)
            | Q(person__archived_at__isnull=False)
            | Q(person__deleted_at__isnull=False)
        )
        .values_list("event_id", flat=True)
    )


def _actor_can_write_event(
    actor: AbstractBaseUser,
    event: Event,
    levels: tuple[str, ...] | None = None,
    blocked_ids: set[int] | None = None,
) -> bool:
    """Smí actor událost měnit? Stejné podmínky jako ``_authorize_event``.

    Seznam předá ``levels`` a ``blocked_ids`` zjištěné jednou pro všechny.
    """

    if levels is None:
        levels = get_visible_access_levels(actor)
    if blocked_ids is None:
        blocked_ids = _events_with_unavailable_participants([event.pk], levels)
    if event.access_level not in levels or event.pk in blocked_ids:
        return False
    if event.place_id is None:
        return True
    try:
        place = event.place
    except Place.DoesNotExist:
        return False
    return place.deleted_at is None and place.access_level in levels


def _can_write_life_event(
    request: HttpRequest,
    *,
    permission: str,
    event: Event | None = None,
) -> bool:
    actor = _current_actor_with_permission(request, permission)
    if actor is None:
        return False
    if event is None:
        return True
    return _actor_can_write_event(actor, event)


def _owned_life_event_kind_codes(
    *,
    person: Person,
    events: list[Event],
) -> dict[int, str]:
    """Map event id to its life event type code when the person owns it."""

    roles_by_event: dict[int, set[str]] = {}
    for event_id, role_code in EventParticipant.objects.filter(
        person=person,
        event_id__in=[event.pk for event in events],
    ).values_list("event_id", "role__code"):
        roles_by_event.setdefault(event_id, set()).add(role_code)
    owned: dict[int, str] = {}
    for event in events:
        kind = get_life_event_kind(event.event_type.code)
        if (
            kind is not None
            and event.event_type.is_system
            and kind.role_code in roles_by_event.get(event.pk, ())
        ):
            owned[event.pk] = kind.code
    return owned


def _life_event_context(
    request: HttpRequest,
    *,
    person: Person,
    events: list[Event] | None = None,
) -> dict[str, object]:
    if events is None:
        events = list(
            get_visible_person_events(
                person=person,
                actor=request.user,
            ).select_related("place")
        )
    annotate_event_labels(
        events,
        person=person,
        actor=request.user,
        suffixes=_identity_suffixes(request),
    )
    owned = _owned_life_event_kind_codes(person=person, events=events)
    change_actor = _current_actor_with_permission(
        request,
        "events.change_event",
    )
    trash_admin = (
        can_view_all_trash(actor=change_actor)
        if change_actor is not None
        else False
    )
    change_levels = (
        get_visible_access_levels(change_actor)
        if change_actor is not None
        else ()
    )
    blocked_ids = (
        _events_with_unavailable_participants(
            [event.pk for event in events], change_levels
        )
        if change_actor is not None
        else set()
    )
    for event in events:
        event.life_edit_url = None
        event.life_edit_label = ""
        event.life_archive_url = None
        event.life_trash_url = None
        kind = get_life_event_kind(owned.get(event.pk, ""))
        if (
            kind is not None
            and change_actor is not None
            and _actor_can_write_event(
                change_actor, event, change_levels, blocked_ids
            )
        ):
            event.life_edit_url = reverse(
                f"people:{kind.url_name}-edit",
                args=(person.pk, event.pk),
            )
            event.life_edit_label = f"Upravit {kind.action_name}"
            event.life_archive_url = reverse(
                "people:event-archive",
                args=(person.pk, event.pk),
            )
            if can_trash_item(
                actor=change_actor,
                created_by_id=event.created_by_id,
                is_trash_admin=trash_admin,
            ):
                event.life_trash_url = reverse(
                    "people:event-trash",
                    args=(person.pk, event.pk),
                )
    active_person = (
        person.archived_at is None and person.deleted_at is None
    )
    add_actions = []
    if active_person and _can_write_life_event(
        request,
        permission="events.add_event",
    ):
        existing = set(owned.values())
        add_actions = [
            {
                "label": f"Přidat {kind.action_name}",
                "url": reverse(
                    f"people:{kind.url_name}-create",
                    args=(person.pk,),
                ),
            }
            for kind in LIFE_EVENT_KINDS
            if kind.repeatable or kind.code not in existing
        ]
    archived_event_count = None
    if change_actor is not None and active_person:
        archived_event_count = get_archived_person_events(
            person=person,
            actor=change_actor,
        ).count()
    return {
        "active_person_tab": "events",
        "events": events,
        "life_event_add_actions": add_actions,
        "archived_event_count": archived_event_count,
    }


def _render_person_events(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    saved: bool = False,
    include_browser_oob: bool = False,
    message: str | None = None,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=(
            "people/partials/person_event_success.html"
            if include_browser_oob
            else "people/partials/person_events.html"
        ),
        context=_life_event_context(
            request,
            person=presentation.person,
        )
        | {"life_event_saved": saved, "life_event_message": message},
    )


def _life_event_input_from_form(
    *,
    form: PersonLifeEventForm,
    event_type: EventType,
) -> EventInput:
    values = form.cleaned_data
    return EventInput(
        event_type=event_type,
        place=values["place"],
        location_detail=values["location_detail"],
        title=values["title"],
        description=values["description"],
        access_level=values["access_level"],
        verification_status=values["verification_status"],
        date_precision=values["date_precision"],
        date_qualifier=values["date_qualifier"],
        start_year=values["start_year"],
        start_month=values["start_month"],
        start_day=values["start_day"],
        end_year=values.get("end_year"),
        end_month=values.get("end_month"),
        end_day=values.get("end_day"),
        original_date_text=values["original_date_text"],
        date_note=values["date_note"],
    )


def _life_event_type_or_404(event_type_code: str) -> EventType:
    if get_life_event_kind(event_type_code) is None:
        raise Http404("Typ události nebyl nalezen.")
    try:
        return EventType.objects.get(
            code=event_type_code,
            is_system=True,
        )
    except EventType.DoesNotExist as exc:
        raise Http404("Typ události nebyl nalezen.") from exc


def _render_life_event_form(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    form: PersonLifeEventForm,
    event_type_code: str,
    mode: str,
    event: Event | None = None,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    if event is not None:
        annotate_event_labels(
            [event],
            person=presentation.person,
            actor=request.user,
            suffixes=_identity_suffixes(request),
        )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_life_event_form.html",
        context={
            "active_person_tab": "events",
            "life_event_form": form,
            "life_event_type_code": event_type_code,
            "life_event_name": (
                get_life_event_kind(event_type_code).action_name
            ),
            "life_event_action_url": reverse(
                f"people:{get_life_event_kind(event_type_code).url_name}"
                f"-{'edit' if mode == 'edit' else 'create'}",
                args=(
                    (presentation.person.pk, event.pk)
                    if mode == "edit"
                    else (presentation.person.pk,)
                ),
            ),
            "life_event_mode": mode,
            "selected_life_event": event,
            "form_submitted": request.method == "POST",
        },
    )


def _refreshed_person_page(
    request: HttpRequest,
    *,
    person_id: int,
) -> tuple[tuple[PersonPresentation, ...], PersonPresentation]:
    if hasattr(request, "_stemma_person_browser"):
        delattr(request, "_stemma_person_browser")
    browser = _person_browser(request)
    presentation = next(
        item
        for item in browser.visible_presentations
        if item.person.pk == person_id
    )
    return browser.presentations, presentation


def _event_archive_context(
    request: HttpRequest,
    *,
    person: Person,
    message: str | None = None,
    return_url: str | None = None,
) -> dict[str, object]:
    archived_events = list(
        get_archived_person_events(person=person, actor=request.user)
    )
    annotate_event_labels(
        archived_events,
        person=person,
        actor=request.user,
        suffixes=_identity_suffixes(request),
    )
    trash_admin = can_view_all_trash(actor=request.user)
    for event in archived_events:
        event.can_trash = can_trash_item(
            actor=request.user,
            created_by_id=event.created_by_id,
            is_trash_admin=trash_admin,
        )
    return {
        "active_person_tab": "events",
        "archived_events": archived_events,
        "event_archive_message": message,
        "item_query_suffix": _archive_item_query_suffix(
            request,
            return_url=return_url,
        ),
    }


def _render_event_archive(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    message: str | None = None,
    include_browser_oob: bool = False,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=(
            "people/partials/person_event_archive_success.html"
            if include_browser_oob
            else "people/partials/person_event_archive.html"
        ),
        context=_event_archive_context(
            request,
            person=presentation.person,
            message=message,
        ),
    )


def _render_person_archive(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    message: str | None = None,
    include_browser_oob: bool = False,
) -> HttpResponse:
    """Sekce z existujících selektorů; bez přístupu k žádné z nich 404."""

    person = presentation.person
    return_url = reverse("people:archive", args=(person.pk,))
    context: dict[str, object] = {
        "archived_record_sections": archived_record_sections(
            person=person,
            actor=request.user,
        ),
        "item_query_suffix": _archive_item_query_suffix(
            request,
            return_url=return_url,
        ),
        "active_person_tab": "archive",
        "person_archive_message": message,
        "show_archived_events": False,
        "show_archived_relationships": False,
    }
    try:
        events = _event_archive_context(
            request,
            person=person,
            return_url=return_url,
        )
    except (PermissionDenied, Person.DoesNotExist):
        pass
    else:
        context |= {
            "show_archived_events": True,
            "archived_events": events["archived_events"],
            "item_query_suffix": events["item_query_suffix"],
        }
    try:
        context["archived_relationships"] = _archived_relationship_entries(
            request,
            person=person,
            item_query_suffix=_archive_item_query_suffix(
                request,
                return_url=return_url,
            ),
        )
    except (PermissionDenied, Person.DoesNotExist):
        pass
    else:
        context["show_archived_relationships"] = True
    if not (
        context["show_archived_events"]
        or context["show_archived_relationships"]
        or context["archived_record_sections"]
    ):
        raise Http404("Archiv nebyl nalezen.")
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=(
            "people/partials/person_archive_success.html"
            if include_browser_oob
            else "people/partials/person_archive.html"
        ),
        context=context,
    )


@require_GET
def person_archive(request: HttpRequest, person_id: int) -> HttpResponse:
    """Souhrnný archiv událostí a vztahů osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_archive(
        request,
        presentations=presentations,
        presentation=presentation,
    )


def _archive_action_done(
    request: HttpRequest,
    *,
    person_id: int,
    message: str,
    return_url: str,
) -> HttpResponse:
    presentations, presentation = _refreshed_person_page(
        request,
        person_id=person_id,
    )
    target = return_url + _person_browser_query_suffix(
        _person_browser(request)
    )
    if request.headers.get("HX-Request") == "true":
        response = _render_person_archive(
            request,
            presentations=presentations,
            presentation=presentation,
            message=message,
            include_browser_oob=True,
        )
        response["HX-Push-Url"] = target
        return response
    messages.success(request, message)
    return redirect(target)


@require_GET
def person_event_archive_list(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz archiv událostí osoby jen pro oprávněného správce."""

    presentations, presentation = _visible_person_page(request, person_id)
    try:
        return _render_event_archive(
            request,
            presentations=presentations,
            presentation=presentation,
        )
    except (PermissionDenied, Person.DoesNotExist) as exc:
        raise Http404("Archiv nebyl nalezen.") from exc


def _event_lifecycle_done(
    request: HttpRequest,
    *,
    person_id: int,
    message: str,
    to_archive: bool,
) -> HttpResponse:
    return_url = _archive_return_url(request, person_id)
    if return_url:
        return _archive_action_done(
            request,
            person_id=person_id,
            message=message,
            return_url=return_url,
        )
    presentations, presentation = _refreshed_person_page(
        request,
        person_id=person_id,
    )
    target = reverse(
        "people:event-archive-list" if to_archive else "people:events",
        args=(person_id,),
    ) + _person_browser_query_suffix(_person_browser(request))
    if request.headers.get("HX-Request") == "true":
        if to_archive:
            response = _render_event_archive(
                request,
                presentations=presentations,
                presentation=presentation,
                message=message,
                include_browser_oob=True,
            )
        else:
            response = _render_person_events(
                request,
                presentations=presentations,
                presentation=presentation,
                include_browser_oob=True,
                message=message,
            )
        response["HX-Push-Url"] = target
        return response
    messages.success(request, message)
    return redirect(target)


def _render_event_lifecycle_confirmation(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    event: Event,
    form: EventArchiveForm | EventRestoreForm | EventTrashForm,
    mode: str,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    kind = get_life_event_kind(event.event_type.code)
    annotate_event_labels(
        [event],
        person=presentation.person,
        actor=request.user,
        suffixes=_identity_suffixes(request),
    )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name={
            "archive": "people/partials/person_event_archive_confirm.html",
            "trash": "people/partials/person_event_trash_confirm.html",
            "restore": "people/partials/person_event_restore_confirm.html",
        }[mode],
        context={
            "active_person_tab": "events",
            "selected_event": event,
            "life_event_kind": kind,
            "event_lifecycle_form": form,
            "archive_return_url": _archive_return_url(
                request,
                presentation.person.pk,
            ),
        },
    )


@require_http_methods(["GET", "POST"])
def person_event_archive(
    request: HttpRequest,
    person_id: int,
    event_id: int,
) -> HttpResponse:
    """Potvrď a proveď archivaci aktivní životní události."""

    presentations, presentation = _visible_person_page(request, person_id)
    if not _can_write_life_event(
        request,
        permission="events.change_event",
    ):
        raise PermissionDenied("K archivaci této události nemáte oprávnění.")
    try:
        event = get_person_life_event_for_update(
            person=presentation.person,
            event=Event(pk=event_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Event.DoesNotExist) as exc:
        raise Http404("Událost nebyla nalezena.") from exc
    form = EventArchiveForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            archive_person_life_event(
                person=presentation.person,
                event=event,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except (Person.DoesNotExist, Event.DoesNotExist) as exc:
            raise Http404("Událost nebyla nalezena.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _event_lifecycle_done(
                request,
                person_id=person_id,
                message="Událost byla archivována.",
                to_archive=False,
            )
    return _render_event_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        event=event,
        form=form,
        mode="archive",
    )


@require_http_methods(["GET", "POST"])
def person_event_restore(
    request: HttpRequest,
    person_id: int,
    event_id: int,
) -> HttpResponse:
    """Potvrď a proveď obnovu archivované životní události."""

    presentations, presentation = _visible_person_page(request, person_id)
    if not _can_write_life_event(
        request,
        permission="events.change_event",
    ):
        raise Http404("Událost nebyla nalezena.")
    try:
        event = get_person_life_event_for_restore(
            person=presentation.person,
            event=Event(pk=event_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Event.DoesNotExist) as exc:
        raise Http404("Událost nebyla nalezena.") from exc
    form = EventRestoreForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            restore_person_life_event(
                person=presentation.person,
                event=event,
                actor=request.user,
            )
        except (Person.DoesNotExist, Event.DoesNotExist) as exc:
            raise Http404("Událost nebyla nalezena.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _event_lifecycle_done(
                request,
                person_id=person_id,
                message="Událost byla obnovena.",
                to_archive=True,
            )
    return _render_event_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        event=event,
        form=form,
        mode="restore",
    )


@require_http_methods(["GET", "POST"])
def person_event_trash(
    request: HttpRequest,
    person_id: int,
    event_id: int,
) -> HttpResponse:
    """Potvrď a proveď přesun životní události (aktivní i archivované) do koše."""

    presentations, presentation = _visible_person_page(request, person_id)
    if not _can_write_life_event(
        request,
        permission="events.change_event",
    ):
        raise PermissionDenied("Ke smazání této události nemáte oprávnění.")
    try:
        event = get_person_life_event_for_trash(
            person=presentation.person,
            event=Event(pk=event_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Event.DoesNotExist) as exc:
        raise Http404("Událost nebyla nalezena.") from exc
    form = EventTrashForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            trash_person_life_event(
                person=presentation.person,
                event=event,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except (Person.DoesNotExist, Event.DoesNotExist) as exc:
            raise Http404("Událost nebyla nalezena.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _event_lifecycle_done(
                request,
                person_id=person_id,
                message="Událost byla přesunuta do koše.",
                to_archive=event.archived_at is not None,
            )
    return _render_event_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        event=event,
        form=form,
        mode="trash",
    )


@require_http_methods(["GET", "POST"])
def person_life_event_create(
    request: HttpRequest,
    person_id: int,
    event_type_code: str,
) -> HttpResponse:
    presentations, presentation = _visible_person_page(request, person_id)
    if not _can_write_life_event(
        request,
        permission="events.add_event",
    ):
        raise PermissionDenied(
            "K vytvoření této události nemáte oprávnění."
        )
    event_type = _life_event_type_or_404(event_type_code)
    kind = get_life_event_kind(event_type_code)
    if (
        not kind.repeatable
        and get_visible_person_life_event(
            person=presentation.person,
            actor=request.user,
            event_type_code=event_type_code,
        )
        is not None
    ):
        raise Http404("Událost nebyla nalezena.")
    candidate = Event(
        event_type=event_type,
        access_level=event_type.default_access_level,
        show_in_overview=event_type.default_show_in_overview,
    )
    form = PersonLifeEventForm(
        request.POST or None,
        instance=candidate,
        actor=request.user,
        kind=kind,
    )
    if request.method == "POST" and form.is_valid():
        try:
            create_person_life_event(
                person=presentation.person,
                event_type_code=event_type_code,
                data=_life_event_input_from_form(
                    form=form,
                    event_type=event_type,
                ),
                actor=request.user,
            )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            presentations, presentation = _refreshed_person_page(
                request,
                person_id=person_id,
            )
            if request.headers.get("HX-Request") == "true":
                response = _render_person_events(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    saved=True,
                    include_browser_oob=True,
                )
                response["HX-Push-Url"] = (
                    reverse("people:events", args=(person_id,))
                    + _person_browser_query_suffix(_person_browser(request))
                )
                return response
            messages.success(
                request,
                get_life_event_kind(event_type_code).saved_message,
            )
            return redirect(
                reverse("people:events", args=(person_id,))
                + _person_browser_query_suffix(_person_browser(request))
            )
    return _render_life_event_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        event_type_code=event_type_code,
        mode="create",
    )


@require_http_methods(["GET", "POST"])
def person_life_event_edit(
    request: HttpRequest,
    person_id: int,
    event_id: int,
    event_type_code: str,
) -> HttpResponse:
    presentations, presentation = _visible_person_page(request, person_id)
    if not _can_write_life_event(
        request,
        permission="events.change_event",
    ):
        raise PermissionDenied(
            "K úpravě této události nemáte oprávnění."
        )
    try:
        event = get_person_life_event_for_update(
            person=presentation.person,
            event=Event(pk=event_id),
            event_type_code=event_type_code,
            actor=request.user,
        )
    except (Person.DoesNotExist, Event.DoesNotExist) as exc:
        raise Http404("Událost nebyla nalezena.") from exc
    form = PersonLifeEventForm(
        request.POST or None,
        instance=event,
        actor=request.user,
        kind=get_life_event_kind(event_type_code),
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_person_life_event(
                person=presentation.person,
                event=event,
                event_type_code=event_type_code,
                data=_life_event_input_from_form(
                    form=form,
                    event_type=event.event_type,
                ),
                actor=request.user,
            )
        except (Person.DoesNotExist, Event.DoesNotExist) as exc:
            raise Http404("Událost nebyla nalezena.") from exc
        except PermissionDenied:
            raise
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            presentations, presentation = _refreshed_person_page(
                request,
                person_id=person_id,
            )
            if request.headers.get("HX-Request") == "true":
                response = _render_person_events(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    saved=True,
                    include_browser_oob=True,
                )
                response["HX-Push-Url"] = (
                    reverse("people:events", args=(person_id,))
                    + _person_browser_query_suffix(_person_browser(request))
                )
                return response
            messages.success(
                request,
                get_life_event_kind(event_type_code).saved_message,
            )
            return redirect(
                reverse("people:events", args=(person_id,))
                + _person_browser_query_suffix(_person_browser(request))
            )
    return _render_life_event_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        event_type_code=event_type_code,
        mode="edit",
        event=event,
    )


def _render_person_place_card(
    request: HttpRequest,
    *,
    tab: str,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    message: str = "",
) -> HttpResponse:
    """Aktuální pohled karty: historický selektor bez archivovaných záznamů."""

    subject = {"person": presentation.person, "actor": request.user}
    if tab == "residences":
        template_name = "people/partials/person_residences.html"
        context = residence_card_context(
            **subject,
            residences=get_visible_person_residences(**subject).filter(
                archived_at__isnull=True
            ),
        )
    else:
        template_name = "people/partials/person_grave_sites.html"
        context = grave_link_card_context(
            **subject,
            links=get_visible_person_grave_site_links(**subject).filter(
                archived_at__isnull=True
            ),
        )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=template_name,
        context=context | {"record_message": message},
    )


@require_GET
def person_residences(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz bezpečný přehled bydlišť osoby a povolené akce."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_place_card(
        request,
        tab="residences",
        presentations=presentations,
        presentation=presentation,
    )


@require_GET
def person_grave_sites(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz bezpečný přehled hrobových míst osoby a povolené akce."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_place_card(
        request,
        tab="grave_sites",
        presentations=presentations,
        presentation=presentation,
    )


@require_GET
def person_materials(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz actor-aware přehled příloh osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    return _render_person_materials(
        request,
        presentations=presentations,
        presentation=presentation,
    )


def _render_person_materials(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    saved: bool = False,
) -> HttpResponse:
    can_change_person = (
        presentation.person.archived_at is None
        and presentation.person.deleted_at is None
        and _current_actor_can_change_person(request)
    )
    upload_form = (
        PersonAttachmentUploadForm(actor=request.user)
        if can_change_person
        else None
    )
    attachment_links = get_visible_person_attachment_links(
        person=presentation.person,
        actor=request.user,
    )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_materials.html",
        context={
            "active_person_tab": "materials",
            "attachment_links": attachment_links,
            "can_add_person_attachment": (
                can_change_person
                and upload_form is not None
                and upload_form.is_configured
            ),
            "attachment_upload_unavailable": (
                can_change_person
                and upload_form is not None
                and not upload_form.is_configured
            ),
            "attachment_saved": saved,
        },
    )


@require_http_methods(["GET", "POST"])
def person_material_attachment_create(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Nahraj a atomicky připoj jednu přílohu k osobě."""

    presentations, presentation = _visible_person_page(request, person_id)
    if (
        presentation.person.archived_at is not None
        or presentation.person.deleted_at is not None
    ):
        raise Http404("Osoba nebyla nalezena.")
    if not _current_actor_can_change_person(request):
        raise PermissionDenied(
            "K nahrání přílohy k osobě nemáte oprávnění."
        )
    form = PersonAttachmentUploadForm(
        request.POST or None,
        request.FILES or None,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        uploaded_file = form.cleaned_data["file"]
        try:
            upload_person_attachment(
                actor=request.user,
                person=presentation.person,
                data=AttachmentUploadInput(
                    category=form.cleaned_data["category"],
                    original_filename=uploaded_file.name,
                    declared_mime_type=(uploaded_file.content_type or ""),
                    display_name=form.cleaned_data["display_name"],
                    description=form.cleaned_data["description"],
                    access_level=form.cleaned_data["access_level"],
                ),
                role=form.cleaned_data["role"],
                stream=uploaded_file,
            )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                response = _render_person_materials(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    saved=True,
                )
                response["HX-Push-Url"] = reverse(
                    "people:materials",
                    args=(presentation.person.pk,),
                )
                return response
            messages.success(request, "Příloha byla nahrána a připojena.")
            return redirect(
                "people:materials",
                person_id=presentation.person.pk,
            )
    _prepare_accessible_form_errors(form)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_material_form.html",
        context={
            "active_person_tab": "materials",
            "attachment_form": form,
            "attachment_upload_configured": form.is_configured,
            "form_submitted": request.method == "POST",
        },
    )


@require_GET
def person_health(request: HttpRequest, person_id: int) -> HttpResponse:
    """Zobraz bezpečný read-only seznam zdravotních záznamů osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    health_records = list_health_records(
        person=presentation.person,
        actor=request.user,
    )
    return _render_health_list(
        request,
        presentations=presentations,
        presentation=presentation,
        health_records=health_records,
    )


def _render_health_list(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    health_records,
    archived: bool = False,
    deleted: bool = False,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_health.html",
        context={
            "active_person_tab": "health",
            "health_records": health_records,
            "can_add_health_record": _current_actor_can_write_health(
                request,
                permission="health.add_healthrecord",
            ),
            "can_manage_health_archive": _current_actor_can_write_health(
                request,
                permission="health.change_healthrecord",
            ),
            "can_manage_deleted_health_records": (
                _current_actor_can_write_health(
                    request,
                    permission="health.delete_healthrecord",
                )
            ),
            "health_record_archived": archived,
            "health_record_deleted": deleted,
        },
    )


@require_GET
def person_health_archive(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Zobraz bezpečný management seznam archivovaných health záznamů."""

    presentations, presentation = _visible_person_page(request, person_id)
    try:
        archived_records = list_archived_health_records(
            person=presentation.person,
            actor=request.user,
        )
    except Person.DoesNotExist as exc:
        raise Http404("Osoba nebyla nalezena.") from exc
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_health_archive.html",
        context={
            "active_person_tab": "health",
            "archived_health_records": archived_records,
        },
    )


@require_GET
def person_health_record_detail(
    request: HttpRequest,
    person_id: int,
    health_record_id: int,
) -> HttpResponse:
    """Zobraz bezpečný read-only detail zdravotního záznamu."""

    presentations, presentation = _visible_person_page(request, person_id)
    health_record = _visible_health_record_or_404(
        request,
        person=presentation.person,
        health_record_id=health_record_id,
    )
    return _render_health_record_detail(
        request,
        presentations=presentations,
        presentation=presentation,
        health_record=health_record,
    )


def _visible_health_record_or_404(
    request: HttpRequest,
    *,
    person: Person,
    health_record_id: int,
) -> HealthRecord:
    try:
        health_record = get_health_record_detail(
            health_record_id=health_record_id,
            actor=request.user,
        )
    except ObjectDoesNotExist as exc:
        raise Http404("Zdravotní záznam nebyl nalezen.") from exc
    if health_record.person_id != person.pk:
        raise Http404("Zdravotní záznam nebyl nalezen.")
    return health_record


def _render_health_record_detail(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    health_record: HealthRecord,
    saved: bool = False,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_health_record.html",
        context={
            "active_person_tab": "health",
            "selected_health_record": health_record,
            "health_attachment_links": list_health_record_attachments(
                health_record=health_record,
                actor=request.user,
            ),
            "health_source_links": list_health_record_sources(
                health_record=health_record,
                actor=request.user,
            ),
            "can_change_health_record": _current_actor_can_write_health(
                request,
                permission="health.change_healthrecord",
                access_level=health_record.access_level,
            ),
            "can_soft_delete_health_record": (
                _current_actor_can_write_health(
                    request,
                    permission="health.delete_healthrecord",
                    access_level=health_record.access_level,
                )
            ),
            "health_record_saved": saved,
        },
    )


def _archived_health_record_or_404(
    request: HttpRequest,
    *,
    person: Person,
    health_record_id: int,
) -> HealthRecord:
    try:
        return get_archived_health_record_for_management(
            health_record_id=health_record_id,
            person=person,
            actor=request.user,
        )
    except (Person.DoesNotExist, HealthRecord.DoesNotExist) as exc:
        raise Http404("Zdravotní záznam nebyl nalezen.") from exc


def _render_health_lifecycle_confirmation(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    health_record: HealthRecord,
    form: (
        HealthRecordArchiveForm
        | HealthRecordRestoreForm
        | HealthRecordSoftDeleteForm
    ),
    mode: str,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    templates = {
        "archive": "people/partials/health_record_archive_confirm.html",
        "restore": "people/partials/health_record_restore_confirm.html",
        "soft_delete": (
            "people/partials/health_record_soft_delete_confirm.html"
        ),
    }
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=templates[mode],
        context={
            "active_person_tab": "health",
            "selected_health_record": health_record,
            "health_lifecycle_form": form,
        },
    )


@require_http_methods(["GET", "POST"])
def person_health_record_archive(
    request: HttpRequest,
    person_id: int,
    health_record_id: int,
) -> HttpResponse:
    """Potvrď a proveď archivaci aktivního zdravotního záznamu."""

    presentations, presentation = _visible_person_page(request, person_id)
    health_record = _visible_health_record_or_404(
        request,
        person=presentation.person,
        health_record_id=health_record_id,
    )
    if not _current_actor_can_write_health(
        request,
        permission="health.change_healthrecord",
        access_level=health_record.access_level,
    ):
        raise PermissionDenied(
            "K archivaci zdravotního záznamu nemáte oprávnění."
        )
    form = HealthRecordArchiveForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        try:
            archive_health_record(
                health_record=health_record,
                person=presentation.person,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except (Person.DoesNotExist, HealthRecord.DoesNotExist) as exc:
            raise Http404("Zdravotní záznam nebyl nalezen.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                response = _render_health_list(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    health_records=list_health_records(
                        person=presentation.person,
                        actor=request.user,
                    ),
                    archived=True,
                )
                response["HX-Push-Url"] = reverse(
                    "people:health",
                    args=(presentation.person.pk,),
                )
                return response
            messages.success(request, "Zdravotní záznam byl archivován.")
            return redirect("people:health", person_id=presentation.person.pk)
    return _render_health_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        health_record=health_record,
        form=form,
        mode="archive",
    )


@require_http_methods(["GET", "POST"])
def person_health_record_restore(
    request: HttpRequest,
    person_id: int,
    health_record_id: int,
) -> HttpResponse:
    """Potvrď a proveď obnovení archivovaného zdravotního záznamu."""

    presentations, presentation = _visible_person_page(request, person_id)
    health_record = _archived_health_record_or_404(
        request,
        person=presentation.person,
        health_record_id=health_record_id,
    )
    form = HealthRecordRestoreForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        try:
            restored_record = restore_archived_health_record(
                health_record=health_record,
                person=presentation.person,
                actor=request.user,
            )
        except (Person.DoesNotExist, HealthRecord.DoesNotExist) as exc:
            raise Http404("Zdravotní záznam nebyl nalezen.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                response = _render_health_record_detail(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    health_record=restored_record,
                )
                response["HX-Push-Url"] = reverse(
                    "people:health-record-detail",
                    args=(presentation.person.pk, restored_record.pk),
                )
                return response
            messages.success(request, "Zdravotní záznam byl obnoven.")
            return redirect(
                "people:health-record-detail",
                person_id=presentation.person.pk,
                health_record_id=restored_record.pk,
            )
    return _render_health_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        health_record=health_record,
        form=form,
        mode="restore",
    )


@require_http_methods(["GET", "POST"])
def person_health_record_soft_delete(
    request: HttpRequest,
    person_id: int,
    health_record_id: int,
) -> HttpResponse:
    """Potvrď a proveď měkké odstranění aktivního health záznamu."""

    presentations, presentation = _visible_person_page(request, person_id)
    health_record = _visible_health_record_or_404(
        request,
        person=presentation.person,
        health_record_id=health_record_id,
    )
    if not _current_actor_can_write_health(
        request,
        permission="health.delete_healthrecord",
        access_level=health_record.access_level,
    ):
        raise PermissionDenied(
            "K odstranění zdravotního záznamu nemáte oprávnění."
        )
    form = HealthRecordSoftDeleteForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        try:
            soft_delete_health_record(
                health_record=health_record,
                person=presentation.person,
                actor=request.user,
                reason=form.cleaned_data["deletion_reason"],
            )
        except (Person.DoesNotExist, HealthRecord.DoesNotExist) as exc:
            raise Http404("Zdravotní záznam nebyl nalezen.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                response = _render_health_list(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    health_records=list_health_records(
                        person=presentation.person,
                        actor=request.user,
                    ),
                    deleted=True,
                )
                response["HX-Push-Url"] = reverse(
                    "people:health",
                    args=(presentation.person.pk,),
                )
                return response
            messages.success(
                request,
                "Zdravotní záznam byl přesunut do koše.",
            )
            return redirect("people:health", person_id=presentation.person.pk)
    return _render_health_lifecycle_confirmation(
        request,
        presentations=presentations,
        presentation=presentation,
        health_record=health_record,
        form=form,
        mode="soft_delete",
    )


def _current_actor_can_write_health(
    request: HttpRequest,
    *,
    permission: str,
    access_level: str | None = None,
) -> bool:
    actor = request.user
    if not actor.is_authenticated or actor.pk is None:
        return False
    user_model = get_user_model()
    try:
        current_actor = user_model._default_manager.get(pk=actor.pk)
    except user_model.DoesNotExist:
        return False
    if not current_actor.is_active or not current_actor.has_perm(permission):
        return False
    permitted_levels = (
        (access_level,)
        if access_level is not None
        else (AccessLevel.RESTRICTED, AccessLevel.ADMIN_ONLY)
    )
    return any(
        can_view_health_record_access(
            actor=current_actor,
            access_level=permitted_level,
        )
        for permitted_level in permitted_levels
    )


def _health_input_from_form(
    *,
    form: HealthRecordForm,
    person: Person,
    place: Place | None,
) -> HealthRecordInput:
    values = form.cleaned_data
    return HealthRecordInput(
        person=person,
        record_type=values["record_type"],
        place=place,
        title=values["title"],
        description=values["description"],
        provider_name=values["provider_name"],
        note=values["note"],
        access_level=values["access_level"],
        verification_status=values["verification_status"],
        date_precision=values["date_precision"],
        date_qualifier=values["date_qualifier"],
        start_year=values["start_year"],
        start_month=values["start_month"],
        start_day=values["start_day"],
        end_year=values["end_year"],
        end_month=values["end_month"],
        end_day=values["end_day"],
        original_date_text=values["original_date_text"],
        date_note=values["date_note"],
    )


def _render_health_form(
    request: HttpRequest,
    *,
    presentations: tuple[PersonPresentation, ...],
    presentation: PersonPresentation,
    form: HealthRecordForm,
    mode: str,
    health_record: HealthRecord | None = None,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/health_record_form.html",
        context={
            "active_person_tab": "health",
            "health_record_form": form,
            "health_form_mode": mode,
            "selected_health_record": health_record,
            "form_submitted": request.method == "POST",
        },
    )


@require_http_methods(["GET", "POST"])
def person_health_record_create(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    presentations, presentation = _visible_person_page(request, person_id)
    if not _current_actor_can_write_health(
        request,
        permission="health.add_healthrecord",
    ):
        raise PermissionDenied("K vytvoření zdravotního záznamu nemáte oprávnění.")
    candidate = HealthRecord(person=presentation.person)
    form = HealthRecordForm(
        request.POST or None,
        instance=candidate,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            health_record = create_health_record(
                data=_health_input_from_form(
                    form=form,
                    person=presentation.person,
                    place=None,
                ),
                actor=request.user,
            )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                response = _render_health_record_detail(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    health_record=health_record,
                    saved=True,
                )
                response["HX-Push-Url"] = reverse(
                    "people:health-record-detail",
                    args=(presentation.person.pk, health_record.pk),
                )
                return response
            messages.success(request, "Zdravotní záznam byl uložen.")
            return redirect(
                "people:health-record-detail",
                person_id=presentation.person.pk,
                health_record_id=health_record.pk,
            )
    return _render_health_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        mode="create",
    )


@require_http_methods(["GET", "POST"])
def person_health_record_edit(
    request: HttpRequest,
    person_id: int,
    health_record_id: int,
) -> HttpResponse:
    presentations, presentation = _visible_person_page(request, person_id)
    health_record = _visible_health_record_or_404(
        request,
        person=presentation.person,
        health_record_id=health_record_id,
    )
    if not _current_actor_can_write_health(
        request,
        permission="health.change_healthrecord",
    ):
        raise PermissionDenied("K úpravě zdravotního záznamu nemáte oprávnění.")
    preserved_place = health_record.place
    form = HealthRecordForm(
        request.POST or None,
        instance=health_record,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            updated_record = update_health_record(
                health_record=health_record,
                data=_health_input_from_form(
                    form=form,
                    person=presentation.person,
                    place=preserved_place,
                ),
                actor=request.user,
            )
        except (Person.DoesNotExist, HealthRecord.DoesNotExist) as exc:
            raise Http404("Zdravotní záznam nebyl nalezen.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                response = _render_health_record_detail(
                    request,
                    presentations=presentations,
                    presentation=presentation,
                    health_record=updated_record,
                    saved=True,
                )
                response["HX-Push-Url"] = reverse(
                    "people:health-record-detail",
                    args=(presentation.person.pk, updated_record.pk),
                )
                return response
            messages.success(request, "Zdravotní záznam byl uložen.")
            return redirect(
                "people:health-record-detail",
                person_id=presentation.person.pk,
                health_record_id=updated_record.pk,
            )
    return _render_health_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        mode="edit",
        health_record=health_record,
    )


def _current_actor_can_change_person(request: HttpRequest) -> bool:
    return (
        _current_actor_with_permission(request, "people.change_person")
        is not None
    )


def _visible_person_or_404(request: HttpRequest, person_id: int) -> Person:
    try:
        return get_visible_person(person_id=person_id, actor=request.user)
    except Person.DoesNotExist as exc:
        raise Http404("Osoba nebyla nalezena.") from exc


def _person_input_from_form(
    *,
    form: PersonForm,
) -> BasicPersonInput:
    return BasicPersonInput(
        category=form.cleaned_data["category"],
        gender=form.cleaned_data["gender"],
        first_name=form.cleaned_data["first_name"],
        last_name=form.cleaned_data["last_name"],
        notes=form.cleaned_data["notes"],
    )


def _person_create_input_from_form(*, form: PersonCreateForm) -> PersonInput:
    return PersonInput(
        category=form.cleaned_data["category"],
        gender=form.cleaned_data["gender"],
        first_name=form.cleaned_data["first_name"],
        last_name=form.cleaned_data["last_name"],
        title_before_name=form.cleaned_data["title_before_name"],
        title_after_name=form.cleaned_data["title_after_name"],
        notes=form.cleaned_data["notes"],
        access_level=form.cleaned_data["access_level"],
    )


def _add_service_errors(
    form: (
        PersonForm
        | PersonCreateForm
        | PersonLifeEventForm
        | PersonRelationshipForm
    ),
    error: ValidationError,
) -> None:
    if hasattr(error, "error_dict"):
        for field_name, field_errors in error.error_dict.items():
            # Chybu části data ukáže formulář u jediného pole data.
            if field_name in DATE_PART_FIELDS and DATE_TEXT_FIELD in form.fields:
                field_name = DATE_TEXT_FIELD
            target = field_name if field_name in form.fields else None
            for field_error in field_errors:
                form.add_error(target, field_error)
        return
    form.add_error(None, error)


def _prepare_accessible_form_errors(
    form: (
        PersonForm
        | PersonCreateForm
        | PersonLifeEventForm
        | PersonRelationshipForm
    ),
) -> None:
    for field_name in form.errors:
        if field_name not in form.fields:
            continue
        field = form.fields[field_name]
        field.widget.attrs["aria-invalid"] = "true"
        described_by = field.widget.attrs.get("aria-describedby", "")
        field.widget.attrs["aria-describedby"] = (
            f"{described_by} id_{field_name}-errors".strip()
        )


@require_http_methods(["GET", "POST"])
def person_create(request: HttpRequest) -> HttpResponse:
    """Create one person through the existing domain service."""

    actor = _current_actor_with_permission(request, "people.add_person")
    if actor is None:
        raise PermissionDenied("K vytvoření osoby nemáte oprávnění.")

    form = PersonCreateForm(request.POST or None, actor=actor)
    if request.method == "POST" and form.is_valid():
        try:
            created_person = create_person(
                data=_person_create_input_from_form(form=form),
                created_by=actor,
            )
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                browser = _person_browser(request)
                presentation = next(
                    item
                    for item in browser.visible_presentations
                    if item.person.pk == created_person.pk
                )
                context = _shell_context(
                    request,
                    selected_person=created_person,
                    presentations=browser.presentations,
                ) | {
                    "selected_person": presentation.person,
                    "selected_facts": presentation.facts,
                }
                response = render(
                    request,
                    "people/partials/person_create_success.html",
                    context,
                )
                response["HX-Push-Url"] = reverse(
                    "people:detail",
                    args=(created_person.pk,),
                ) + _person_browser_query_suffix(browser)
                return response
            messages.success(request, "Osoba byla vytvořena.")
            return redirect(
                reverse("people:detail", args=(created_person.pk,))
                + _person_browser_query_suffix(_person_browser(request))
            )

    _prepare_accessible_form_errors(form)
    context = _shell_context(request) | {
        "person_create_form": form,
        "form_submitted": request.method == "POST",
    }
    if request.headers.get("HX-Request") == "true":
        return render(request, "people/partials/person_create_form.html", context)
    return render(
        request,
        "people/person_shell.html",
        context,
    )


@require_http_methods(["GET", "POST"])
def person_edit(request: HttpRequest, person_id: int) -> HttpResponse:
    """Uprav základní údaje viditelné osoby přes doménovou službu."""

    person = _visible_person_or_404(request, person_id)
    if not _current_actor_can_change_person(request):
        raise PermissionDenied("K úpravě osoby nemáte oprávnění.")

    form = PersonForm(request.POST or None, instance=person)
    if request.method == "POST" and form.is_valid():
        try:
            updated_person = update_person_basic(
                person=person,
                data=_person_input_from_form(form=form),
                actor=request.user,
            )
        except Person.DoesNotExist as error:
            raise Http404("Osoba nebyla nalezena.") from error
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            if request.headers.get("HX-Request") == "true":
                context = _shell_context(
                    request,
                    selected_person=updated_person,
                )
                response = render(
                    request,
                    "people/partials/person_update_success.html",
                    context,
                )
                response["HX-Push-Url"] = reverse(
                    "people:detail",
                    args=(updated_person.pk,),
                ) + _person_browser_query_suffix(_person_browser(request))
                return response
            messages.success(request, "Změny byly uloženy.")
            return redirect(
                reverse("people:detail", args=(updated_person.pk,))
                + _person_browser_query_suffix(_person_browser(request))
            )

    _prepare_accessible_form_errors(form)
    context = _shell_context(request, selected_person=person) | {
        "selected_person": person,
        "person_form": form,
        "form_submitted": request.method == "POST",
    }
    if request.headers.get("HX-Request") == "true":
        return render(request, "people/partials/person_form.html", context)
    return render(
        request,
        "people/person_shell.html",
        context,
    )


def not_found(
    request: HttpRequest,
    exception: Exception,
) -> HttpResponse:
    """Vrať jednotný použitelný stav pro neexistující i skrytý cíl."""

    template_name = (
        "people/partials/not_found.html"
        if request.headers.get("HX-Request") == "true"
        else "404.html"
    )
    return render(
        request,
        template_name,
        {"login_return_path": "/"},
        status=404,
    )
