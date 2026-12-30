"""Sekce Místa: seznam, detail, zápis, archiv a obnova."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from people.views import _add_service_errors, _prepare_accessible_form_errors

from .forms import ArchiveReasonForm, PlaceForm
from .models import Place
from .place_selectors import (
    PLACE_CHANGE_PERMISSION,
    actor_has_permission,
    get_visible_places,
)
from .place_services import PlaceInput
from .use_cases import (
    PLACE_ADD_PERMISSION,
    archive_visible_place,
    create_visible_place,
    get_place_for_change,
    restore_visible_place,
    update_visible_place,
)

_PLACE_FIELDS = (
    "name",
    "place_type",
    "parent",
    "country",
    "description",
    "latitude",
    "longitude",
    "coordinate_precision_m",
    "access_level",
    "verification_status",
)
_QUERY_MAX_LENGTH = 200


def _render(
    request: HttpRequest,
    template: str,
    context: dict[str, object],
) -> HttpResponse:
    if request.headers.get("HX-Request") == "true":
        return render(request, template, context)
    return render(
        request,
        "places/place_shell.html",
        context | {"place_content_template": template},
    )


def _can(request: HttpRequest, permission: str) -> bool:
    return actor_has_permission(actor=request.user, permission=permission)


def _render_list(request: HttpRequest, message: str = "") -> HttpResponse:
    query = " ".join(request.GET.get("q", "").split())[:_QUERY_MAX_LENGTH]
    places = get_visible_places(actor=request.user, query=query)
    can_change = _can(request, PLACE_CHANGE_PERMISSION)
    return _render(
        request,
        "places/partials/place_list.html",
        {
            "places": places.filter(archived_at__isnull=True),
            "place_query": query,
            "can_add_place": _can(request, PLACE_ADD_PERMISSION),
            "archived_place_count": (
                get_visible_places(actor=request.user)
                .filter(archived_at__isnull=False)
                .count()
                if can_change
                else None
            ),
            "place_message": message,
        },
    )


@require_GET
def place_list(request: HttpRequest) -> HttpResponse:
    """Aktivní místa viditelná pro actora s hledáním podle názvu."""

    return _render_list(request)


def _render_archive(request: HttpRequest, message: str = "") -> HttpResponse:
    if not _can(request, PLACE_CHANGE_PERMISSION):
        raise Http404("Archiv nebyl nalezen.")
    return _render(
        request,
        "places/partials/place_archive.html",
        {
            "places": get_visible_places(actor=request.user)
            .filter(archived_at__isnull=False)
            .order_by("-archived_at", "-pk"),
            "place_message": message,
        },
    )


@require_GET
def place_archive_list(request: HttpRequest) -> HttpResponse:
    """Archiv míst; bez oprávnění se chová jako neexistující."""

    return _render_archive(request)


def _render_detail(
    request: HttpRequest,
    place_id: int,
    message: str = "",
) -> HttpResponse:
    visible_places = get_visible_places(actor=request.user)
    place = visible_places.filter(pk=place_id).first()
    if place is None:
        raise Http404("Místo nebylo nalezeno.")
    return _render(
        request,
        "places/partials/place_detail.html",
        {
            "place": place,
            # Archivované nadřazené místo se ukáže názvem, odkaz dostane jen
            # ten, kdo smí otevřít jeho detail.
            "parent_url": (
                reverse("places:detail", args=(place.parent_id,))
                if place.presentation_parent_name
                and visible_places.filter(pk=place.parent_id).exists()
                else ""
            ),
            "can_change_place": _can(request, PLACE_CHANGE_PERMISSION),
            "place_message": message,
        },
    )


@require_GET
def place_detail(request: HttpRequest, place_id: int) -> HttpResponse:
    """Detail místa bez údajů o jeho použití (mohly by prozradit skryté)."""

    return _render_detail(request, place_id)


def _done(request: HttpRequest, target: str, message: str, renderer):
    """Po úspěchu přesměruj; v HTMX režimu vykresli cíl rovnou."""

    if request.headers.get("HX-Request") == "true":
        response = renderer()
        response["HX-Push-Url"] = target
        return response
    messages.success(request, message)
    return redirect(target)


def _input_from_form(form: PlaceForm) -> PlaceInput:
    return PlaceInput(
        **{name: form.cleaned_data[name] for name in _PLACE_FIELDS}
    )


def _render_form(
    request: HttpRequest,
    *,
    form: PlaceForm,
    title: str,
    url: str,
    cancel_url: str,
) -> HttpResponse:
    _prepare_accessible_form_errors(form)
    return _render(
        request,
        "places/partials/place_form.html",
        {
            "place_form": form,
            "place_form_title": title,
            "place_form_url": url,
            "place_cancel_url": cancel_url,
            "form_submitted": request.method == "POST",
        },
    )


@require_http_methods(["GET", "POST"])
def place_create(request: HttpRequest) -> HttpResponse:
    """Vytvoř místo."""

    if not _can(request, PLACE_ADD_PERMISSION):
        raise PermissionDenied("K vytvoření místa nemáte oprávnění.")
    form = PlaceForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            place = create_visible_place(
                data=_input_from_form(form),
                actor=request.user,
                confirm_duplicate=form.cleaned_data["confirm_duplicate"],
            )
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            message = "Místo bylo vytvořeno."
            return _done(
                request,
                reverse("places:detail", args=(place.pk,)),
                message,
                lambda: _render_detail(request, place.pk, message),
            )
    return _render_form(
        request,
        form=form,
        title="Přidat místo",
        url=reverse("places:create"),
        cancel_url=reverse("places:list"),
    )


def _place_or_404(
    request: HttpRequest,
    place_id: int,
    *,
    archived: bool = False,
) -> Place:
    try:
        return get_place_for_change(
            place=Place(pk=place_id),
            actor=request.user,
            archived=archived,
        )
    except Place.DoesNotExist as exc:
        raise Http404("Místo nebylo nalezeno.") from exc


@require_http_methods(["GET", "POST"])
def place_edit(request: HttpRequest, place_id: int) -> HttpResponse:
    """Uprav aktivní místo."""

    place = _place_or_404(request, place_id)
    form = PlaceForm(
        request.POST or None,
        instance=place,
        actor=request.user,
    )
    detail_url = reverse("places:detail", args=(place_id,))
    if request.method == "POST" and form.is_valid():
        try:
            update_visible_place(
                place=place,
                data=_input_from_form(form),
                actor=request.user,
            )
        except Place.DoesNotExist as exc:
            raise Http404("Místo nebylo nalezeno.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            message = "Místo bylo uloženo."
            return _done(
                request,
                detail_url,
                message,
                lambda: _render_detail(request, place_id, message),
            )
    return _render_form(
        request,
        form=form,
        title="Upravit místo",
        url=reverse("places:edit", args=(place_id,)),
        cancel_url=detail_url,
    )


@require_http_methods(["GET", "POST"])
def place_archive(request: HttpRequest, place_id: int) -> HttpResponse:
    """Potvrď a proveď archivaci místa."""

    place = _place_or_404(request, place_id)
    form = ArchiveReasonForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            archive_visible_place(
                place=place,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except Place.DoesNotExist as exc:
            raise Http404("Místo nebylo nalezeno.") from exc
        except ValidationError as error:
            form.add_error(None, error)
        else:
            message = "Místo bylo archivováno."
            return _done(
                request,
                reverse("places:list"),
                message,
                lambda: _render_list(request, message),
            )
    return _render(
        request,
        "places/partials/place_archive_confirm.html",
        {"place": place, "place_archive_form": form},
    )


@require_http_methods(["GET", "POST"])
def place_restore(request: HttpRequest, place_id: int) -> HttpResponse:
    """Potvrď a proveď obnovu archivovaného místa."""

    try:
        place = _place_or_404(request, place_id, archived=True)
    except PermissionDenied as exc:
        raise Http404("Místo nebylo nalezeno.") from exc
    if request.method == "POST":
        try:
            restore_visible_place(place=place, actor=request.user)
        except (Place.DoesNotExist, PermissionDenied) as exc:
            raise Http404("Místo nebylo nalezeno.") from exc
        message = "Místo bylo obnoveno."
        return _done(
            request,
            reverse("places:archive-list"),
            message,
            lambda: _render_archive(request, message),
        )
    return _render(
        request,
        "places/partials/place_restore_confirm.html",
        {"place": place},
    )
