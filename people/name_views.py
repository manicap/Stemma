"""Alternativní jména osoby: přehled, formulář, archiv a obnova."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .forms import PersonNameArchiveForm, PersonNameForm
from .models import Person, PersonName
from .name_selectors import get_archived_person_names
from .services import PersonNameInput
from .use_cases import (
    archive_alternative_name,
    create_alternative_name,
    get_alternative_name_for_change,
    restore_alternative_name,
    update_alternative_name,
)
from .views import (
    _add_service_errors,
    _current_actor_with_permission,
    _person_browser,
    _person_browser_query_suffix,
    _prepare_accessible_form_errors,
    _refreshed_person_page,
    _render_person_content,
    _visible_person_page,
)

_NAME_FIELDS = (
    "name_type",
    "value",
    "note",
    "access_level",
    "verification_status",
    "date_precision",
    "date_qualifier",
    "start_year",
    "start_month",
    "start_day",
    "end_year",
    "end_month",
    "end_day",
    "original_date_text",
    "date_note",
)


def _input_from_form(form: PersonNameForm) -> PersonNameInput:
    data = form.cleaned_data
    return PersonNameInput(
        **{
            name: (
                data.get(name)
                if data.get(name) is not None
                else ("" if name in ("note", "original_date_text", "date_note") else None)
            )
            for name in _NAME_FIELDS
        }
    )


def _query_suffix(request: HttpRequest) -> str:
    return _person_browser_query_suffix(_person_browser(request))


def _require(request: HttpRequest, permission: str, message: str) -> None:
    if _current_actor_with_permission(request, permission) is None:
        raise PermissionDenied(message)


def _done(
    request: HttpRequest,
    *,
    person_id: int,
    message: str,
    to_archive: bool = False,
) -> HttpResponse:
    target = reverse(
        "people:name-archive-list" if to_archive else "people:detail",
        args=(person_id,),
    ) + _query_suffix(request)
    if request.headers.get("HX-Request") == "true":
        presentations, presentation = _refreshed_person_page(
            request,
            person_id=person_id,
        )
        if to_archive:
            response = _render_archive(
                request,
                presentations=presentations,
                presentation=presentation,
                message=message,
            )
        else:
            response = _render_person_content(
                request,
                presentations=presentations,
                presentation=presentation,
                template_name="people/partials/person_detail.html",
                context={
                    "active_person_tab": "overview",
                    "person_name_message": message,
                },
            )
        response["HX-Push-Url"] = target
        return response
    messages.success(request, message)
    return redirect(target)


def _render_form(
    request,
    *,
    presentations,
    presentation,
    form: PersonNameForm,
    title: str,
    url: str,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_name_form.html",
        context={
            "active_person_tab": "overview",
            "person_name_form": form,
            "person_name_form_title": title,
            "person_name_form_url": url + _query_suffix(request),
            "form_submitted": request.method == "POST",
        },
    )


@require_http_methods(["GET", "POST"])
def person_name_create(request: HttpRequest, person_id: int) -> HttpResponse:
    """Přidej osobě alternativní jméno."""

    presentations, presentation = _visible_person_page(request, person_id)
    _require(
        request,
        "people.add_personname",
        "K přidání jména nemáte oprávnění.",
    )
    form = PersonNameForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            create_alternative_name(
                person=presentation.person,
                data=_input_from_form(form),
                actor=request.user,
            )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _done(
                request,
                person_id=person_id,
                message="Jméno bylo přidáno.",
            )
    return _render_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Přidat jméno",
        url=reverse("people:name-create", args=(person_id,)),
    )


def _name_or_404(request, presentation, name_id: int, *, archived=False):
    try:
        return get_alternative_name_for_change(
            person=presentation.person,
            person_name=PersonName(pk=name_id),
            actor=request.user,
            archived=archived,
        )
    except (Person.DoesNotExist, PersonName.DoesNotExist) as exc:
        raise Http404("Jméno nebylo nalezeno.") from exc


@require_http_methods(["GET", "POST"])
def person_name_edit(
    request: HttpRequest,
    person_id: int,
    name_id: int,
) -> HttpResponse:
    """Uprav aktivní alternativní jméno."""

    presentations, presentation = _visible_person_page(request, person_id)
    _require(
        request,
        "people.change_personname",
        "K úpravě jména nemáte oprávnění.",
    )
    person_name = _name_or_404(request, presentation, name_id)
    form = PersonNameForm(
        request.POST or None,
        instance=person_name,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_alternative_name(
                person=presentation.person,
                person_name=person_name,
                data=_input_from_form(form),
                actor=request.user,
            )
        except (Person.DoesNotExist, PersonName.DoesNotExist) as exc:
            raise Http404("Jméno nebylo nalezeno.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _done(
                request,
                person_id=person_id,
                message="Jméno bylo uloženo.",
            )
    return _render_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Upravit jméno",
        url=reverse("people:name-edit", args=(person_id, name_id)),
    )


def _render_confirm(
    request,
    *,
    presentations,
    presentation,
    person_name: PersonName,
    form: PersonNameArchiveForm | None,
    template: str,
) -> HttpResponse:
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=template,
        context={
            "active_person_tab": "overview",
            "selected_person_name": person_name,
            "person_name_lifecycle_form": form,
        },
    )


@require_http_methods(["GET", "POST"])
def person_name_archive(
    request: HttpRequest,
    person_id: int,
    name_id: int,
) -> HttpResponse:
    """Potvrď a proveď archivaci jména."""

    presentations, presentation = _visible_person_page(request, person_id)
    _require(
        request,
        "people.change_personname",
        "K archivaci jména nemáte oprávnění.",
    )
    person_name = _name_or_404(request, presentation, name_id)
    form = PersonNameArchiveForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            archive_alternative_name(
                person=presentation.person,
                person_name=person_name,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except (Person.DoesNotExist, PersonName.DoesNotExist) as exc:
            raise Http404("Jméno nebylo nalezeno.") from exc
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return _done(
                request,
                person_id=person_id,
                message="Jméno bylo archivováno.",
            )
    return _render_confirm(
        request,
        presentations=presentations,
        presentation=presentation,
        person_name=person_name,
        form=form,
        template="people/partials/person_name_archive_confirm.html",
    )


def _render_archive(request, *, presentations, presentation, message=None):
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/person_name_archive.html",
        context={
            "active_person_tab": "overview",
            "archived_person_names": get_archived_person_names(
                person=presentation.person,
                actor=request.user,
            ),
            "person_name_archive_message": message,
        },
    )


@require_GET
def person_name_archive_list(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Archiv jmen osoby; bez oprávnění se chová jako neexistující."""

    presentations, presentation = _visible_person_page(request, person_id)
    try:
        return _render_archive(
            request,
            presentations=presentations,
            presentation=presentation,
        )
    except (PermissionDenied, Person.DoesNotExist) as exc:
        raise Http404("Archiv nebyl nalezen.") from exc


@require_http_methods(["GET", "POST"])
def person_name_restore(
    request: HttpRequest,
    person_id: int,
    name_id: int,
) -> HttpResponse:
    """Potvrď a proveď obnovu archivovaného jména."""

    presentations, presentation = _visible_person_page(request, person_id)
    try:
        person_name = _name_or_404(
            request, presentation, name_id, archived=True
        )
    except PermissionDenied as exc:
        raise Http404("Jméno nebylo nalezeno.") from exc
    if request.method == "POST":
        try:
            restore_alternative_name(
                person=presentation.person,
                person_name=person_name,
                actor=request.user,
            )
        except (
            Person.DoesNotExist,
            PersonName.DoesNotExist,
            PermissionDenied,
        ) as exc:
            raise Http404("Jméno nebylo nalezeno.") from exc
        return _done(
            request,
            person_id=person_id,
            message="Jméno bylo obnoveno.",
            to_archive=True,
        )
    return _render_confirm(
        request,
        presentations=presentations,
        presentation=presentation,
        person_name=person_name,
        form=None,
        template="people/partials/person_name_restore_confirm.html",
    )
