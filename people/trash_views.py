"""Stránka osobního koše: seznam, obnova, trvalé smazání, vysypání."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from events.models import Event
from events.use_cases import (
    purge_trashed_life_event,
    restore_trashed_life_event,
)

from .models import Relationship
from .trash import (
    TRASH_KIND_EVENT,
    TRASH_KIND_RELATIONSHIP,
    TrashItem,
    empty_own_trash,
    get_trash_item,
    get_trash_items,
    trash_access,
)
from .use_cases import (
    purge_trashed_relationship,
    restore_trashed_person_relationship,
)

_KIND_SLUGS = {
    "udalost": TRASH_KIND_EVENT,
    "vazba": TRASH_KIND_RELATIONSHIP,
}


def _error_messages(error: ValidationError) -> list[str]:
    return list(error.messages)


def _access_or_404(request: HttpRequest):
    access = trash_access(actor=request.user)
    if access is None:
        raise Http404("Stránka nebyla nalezena.")
    return access


def _item_or_404(request: HttpRequest, kind_slug: str, pk: int) -> TrashItem:
    kind = _KIND_SLUGS.get(kind_slug)
    if kind is None:
        raise Http404("Položka nebyla nalezena.")
    _access_or_404(request)
    try:
        return get_trash_item(actor=request.user, kind=kind, pk=pk)
    except (LookupError, PermissionDenied) as exc:
        raise Http404("Položka nebyla nalezena.") from exc


def _render_list(
    request: HttpRequest,
    *,
    errors: list[str] | None = None,
) -> HttpResponse:
    access = _access_or_404(request)
    items = get_trash_items(actor=request.user)
    own_count = sum(1 for item in items if item.is_own)
    return render(
        request,
        "people/trash.html",
        {
            "trash_items": items,
            "trash_own_count": own_count,
            "trash_sees_all": access.sees_all,
            "trash_errors": errors or [],
        },
    )


@require_GET
def trash_list(request: HttpRequest) -> HttpResponse:
    """Zobraz osobní koš (admin vidí i koše ostatních)."""

    return _render_list(request)


@require_POST
def trash_restore(
    request: HttpRequest,
    kind: str,
    pk: int,
) -> HttpResponse:
    """Vrať položku z koše tam, odkud byla smazána."""

    item = _item_or_404(request, kind, pk)
    try:
        if item.kind == TRASH_KIND_EVENT:
            restore_trashed_life_event(event=item.object, actor=request.user)
        else:
            restore_trashed_person_relationship(
                relationship=item.object,
                actor=request.user,
            )
    except (Event.DoesNotExist, Relationship.DoesNotExist, PermissionDenied) as exc:
        raise Http404("Položka nebyla nalezena.") from exc
    except ValidationError as error:
        return _render_list(request, errors=_error_messages(error))
    messages.success(
        request,
        "Položka byla obnovena"
        + (" do archivu." if item.was_archived else "."),
    )
    return redirect("trash:list")


@require_http_methods(["GET", "POST"])
def trash_purge(
    request: HttpRequest,
    kind: str,
    pk: int,
) -> HttpResponse:
    """Potvrď a proveď trvalé smazání jedné položky z koše."""

    item = _item_or_404(request, kind, pk)
    errors: list[str] = []
    if request.method == "POST":
        try:
            if item.kind == TRASH_KIND_EVENT:
                purge_trashed_life_event(event=item.object, actor=request.user)
            else:
                purge_trashed_relationship(
                    relationship=item.object,
                    actor=request.user,
                )
        except (
            Event.DoesNotExist,
            Relationship.DoesNotExist,
            PermissionDenied,
        ) as exc:
            raise Http404("Položka nebyla nalezena.") from exc
        except ValidationError as error:
            errors = _error_messages(error)
        else:
            messages.success(request, "Položka byla trvale smazána.")
            return redirect("trash:list")
    return render(
        request,
        "people/trash_purge_confirm.html",
        {"trash_item": item, "trash_errors": errors},
    )


@require_http_methods(["GET", "POST"])
def trash_empty(request: HttpRequest) -> HttpResponse:
    """Potvrď a proveď vysypání vlastního koše (i pro admina jen vlastní)."""

    _access_or_404(request)
    own_items = get_trash_items(actor=request.user, own_only=True)
    if request.method == "POST":
        purged, failed = empty_own_trash(actor=request.user)
        message = f"Koš byl vysypán (trvale smazáno položek: {purged})."
        if failed:
            message += (
                f" Nelze smazat {failed} položek s přílohami nebo zdroji; "
                "zůstaly v koši."
            )
        messages.success(request, message)
        return redirect("trash:list")
    return render(
        request,
        "people/trash_empty_confirm.html",
        {"trash_own_count": len(own_items)},
    )
