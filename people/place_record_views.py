"""Společné HTTP průchody bydlišť a hrobů: archiv, obnova a smazání."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from places.forms import ArchiveReasonForm
from places.place_selectors import (
    actor_has_permission,
    get_visible_access_levels,
)
from places.use_cases import require_trash_author

from .models import Person
from .place_record_cards import (
    RECORD_KINDS,
    RecordKind,
    archived_record_entries,
)
from .views import (
    _archive_action_done,
    _archive_item_query_suffix,
    _archive_return_url,
    _person_browser,
    _person_browser_query_suffix,
    _prepare_accessible_form_errors,
    _refreshed_person_page,
    _render_person_content,
    _render_person_place_card,
    _visible_person_page,
)

_CONFIRM_TEXTS = {
    "archive": {
        "title": "Archivovat {noun}",
        "text": "zmizí z karty osoby i z PDF. Později ho lze z archivu obnovit.",
        "submit": "Archivovat",
        "done": "Záznam byl archivován.",
    },
    "restore": {
        "title": "Obnovit {noun}",
        "text": "se vrátí z archivu na kartu osoby.",
        "submit": "Obnovit",
        "done": "Záznam byl obnoven.",
    },
    "trash": {
        "title": "Smazat {noun}",
        "text": (
            "se přesune do vašeho osobního koše. Kromě správce ho nikdo jiný "
            "neuvidí. Z koše ho lze obnovit do stavu před smazáním, nebo "
            "trvale smazat."
        ),
        "submit": "Přesunout do koše",
        "done": "Záznam byl přesunut do koše.",
    },
}


def query_suffix(request: HttpRequest) -> str:
    return _person_browser_query_suffix(_person_browser(request))


def require_permission(
    request: HttpRequest,
    permission: str,
    message: str,
) -> None:
    if not actor_has_permission(actor=request.user, permission=permission):
        raise PermissionDenied(message)


def record_saved(
    request: HttpRequest,
    *,
    kind: RecordKind,
    person_id: int,
    message: str,
    to_archive: bool = False,
) -> HttpResponse:
    """Vrať uživatele na kartu, do archivu, nebo do souhrnného archivu."""

    return_url = _archive_return_url(request, person_id)
    if return_url:
        return _archive_action_done(
            request,
            person_id=person_id,
            message=message,
            return_url=return_url,
        )
    target = (
        kind.url("archive-list", person_id)
        if to_archive
        else reverse(kind.card_url_name, args=(person_id,))
    ) + query_suffix(request)
    if request.headers.get("HX-Request") != "true":
        messages.success(request, message)
        return redirect(target)
    presentations, presentation = _refreshed_person_page(
        request,
        person_id=person_id,
    )
    if to_archive:
        response = _render_archive(
            request,
            kind=kind,
            presentations=presentations,
            presentation=presentation,
            message=message,
        )
    else:
        response = _render_person_place_card(
            request,
            tab=kind.tab,
            presentations=presentations,
            presentation=presentation,
            message=message,
        )
    response["HX-Push-Url"] = target
    return response


def render_record_form(
    request: HttpRequest,
    *,
    kind: RecordKind,
    presentations,
    presentation,
    form,
    title: str,
    url: str,
    notes: tuple[str, ...] = (),
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/place_record_form.html",
        context={
            "active_person_tab": kind.tab,
            "record_kind": kind,
            "record_form": form,
            "record_form_title": title,
            "record_form_notes": notes,
            "record_form_url": url + query_suffix(request),
            "record_cancel_url": reverse(
                kind.card_url_name, args=(presentation.person.pk,)
            ),
            "form_submitted": request.method == "POST",
        },
    )


def _render_archive(
    request: HttpRequest,
    *,
    kind: RecordKind,
    presentations,
    presentation,
    message: str = "",
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/place_record_archive.html",
        context={
            "active_person_tab": kind.tab,
            "record_kind": kind,
            "record_card_url": reverse(
                kind.card_url_name, args=(presentation.person.pk,)
            ),
            "record_entries": archived_record_entries(
                kind=kind,
                person=presentation.person,
                actor=request.user,
            ),
            "record_message": message,
            "item_query_suffix": query_suffix(request),
        },
    )


@require_GET
def place_record_archive_list(
    request: HttpRequest,
    person_id: int,
    kind: str,
) -> HttpResponse:
    """Archiv jednoho druhu; bez oprávnění se chová jako neexistující."""

    presentations, presentation = _visible_person_page(request, person_id)
    try:
        return _render_archive(
            request,
            kind=RECORD_KINDS[kind],
            presentations=presentations,
            presentation=presentation,
        )
    except PermissionDenied as exc:
        raise Http404("Archiv nebyl nalezen.") from exc


@require_http_methods(["GET", "POST"])
def place_record_lifecycle(
    request: HttpRequest,
    person_id: int,
    record_id: int,
    kind: str,
    mode: str,
) -> HttpResponse:
    """Potvrď a proveď archivaci, obnovu z archivu nebo přesun do koše."""

    record_kind = RECORD_KINDS[kind]
    model = record_kind.model
    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    if not actor_has_permission(
        actor=request.user,
        permission=record_kind.change_permission,
    ):
        if mode == "restore":
            # Archiv se bez oprávnění chová jako neexistující.
            raise Http404("Záznam nebyl nalezen.")
        raise PermissionDenied("K této změně nemáte oprávnění.")
    try:
        record = record_kind.get_for_change(
            person=person,
            record=model(pk=record_id),
            actor=request.user,
            archived=None if mode == "trash" else mode == "restore",
        )
        if mode == "trash":
            require_trash_author(record=record, actor=request.user)
    except (Person.DoesNotExist, model.DoesNotExist) as exc:
        raise Http404("Záznam nebyl nalezen.") from exc
    form = (
        ArchiveReasonForm(request.POST if request.method == "POST" else None)
        if mode != "restore"
        else None
    )
    errors: list[str] = []
    texts = _CONFIRM_TEXTS[mode]
    if request.method == "POST" and (form is None or form.is_valid()):
        values = {"person": person, "record": record, "actor": request.user}
        try:
            if mode == "restore":
                record_kind.restore(**values)
            else:
                action = (
                    record_kind.archive
                    if mode == "archive"
                    else record_kind.trash
                )
                action(**values, reason=form.cleaned_data["reason"])
        except (Person.DoesNotExist, model.DoesNotExist) as exc:
            raise Http404("Záznam nebyl nalezen.") from exc
        except ValidationError as error:
            errors = list(error.messages)
        else:
            return record_saved(
                request,
                kind=record_kind,
                person_id=person_id,
                message=texts["done"],
                to_archive=record.archived_at is not None,
            )
    return_url = _archive_return_url(request, person_id)
    cancel_url = return_url or (
        record_kind.url("archive-list", person_id)
        if record.archived_at
        else reverse(record_kind.card_url_name, args=(person_id,))
    )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/place_record_confirm.html",
        context={
            "active_person_tab": record_kind.tab,
            "record_kind": record_kind,
            "record_description": record_kind.describe(
                record, get_visible_access_levels(request.user)
            ),
            "record_reason_form": form,
            "record_errors": errors,
            "record_confirm_title": texts["title"].format(
                noun=record_kind.noun
            ),
            "record_confirm_text": texts["text"],
            "record_confirm_submit": texts["submit"],
            "record_confirm_url": record_kind.url(mode, person_id, record_id)
            + _archive_item_query_suffix(request, return_url=return_url),
            "record_cancel_url": cancel_url,
            "archive_return_url": return_url,
        },
    )
