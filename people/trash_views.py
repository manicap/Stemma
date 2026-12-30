"""Stránka osobního koše: seznam, obnova, trvalé smazání, vysypání."""

from django.contrib import messages
from django.core.exceptions import (
    ObjectDoesNotExist,
    PermissionDenied,
    ValidationError,
)
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from common.text import czech_plural
from health.use_cases import restore_soft_deleted_health_record
from events.use_cases import (
    purge_trashed_life_event,
    restore_trashed_life_event,
)

from materials.selectors import PURGE_BLOCKED_MESSAGE

from .place_record_cards import RECORD_KINDS
from .trash import (
    TRASH_KIND_EVENT,
    TRASH_KIND_HEALTH,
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
    "zdravotni-zaznam": TRASH_KIND_HEALTH,
} | {kind.trash_slug: slug for slug, kind in RECORD_KINDS.items()
    if kind.trash
}
# Zdravotní záznam trvalé smazání nemá (ACP-011, doplněk A).
_PURGE_KIND_SLUGS = {
    slug: kind
    for slug, kind in _KIND_SLUGS.items()
    if kind != TRASH_KIND_HEALTH
}


def _error_messages(error: ValidationError) -> list[str]:
    return list(error.messages)


def _access_or_404(request: HttpRequest):
    access = trash_access(actor=request.user)
    if access is None:
        raise Http404("Stránka nebyla nalezena.")
    return access


def _item_or_404(
    request: HttpRequest,
    kind_slug: str,
    pk: int,
    *,
    kinds: dict[str, str] = _KIND_SLUGS,
) -> TrashItem:
    kind = kinds.get(kind_slug)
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
    # Tlačítko vysypání počítá jen položky, které lze opravdu smazat.
    own_count = sum(
        1
        for item in items
        if item.is_own and item.kind != TRASH_KIND_HEALTH
    )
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
        elif item.kind == TRASH_KIND_HEALTH:
            restore_soft_deleted_health_record(
                health_record=item.object,
                person=item.object.person,
                actor=request.user,
            )
        elif item.kind in RECORD_KINDS:
            RECORD_KINDS[item.kind].restore_trashed(
                record=item.object,
                actor=request.user,
            )
        else:
            restore_trashed_person_relationship(
                relationship=item.object,
                actor=request.user,
            )
    except (ObjectDoesNotExist, PermissionDenied) as exc:
        raise Http404("Položka nebyla nalezena.") from exc
    except ValidationError as error:
        return _render_list(request, errors=_error_messages(error))
    messages.success(
        request,
        "Položka byla obnovena"
        + (" do archivu." if item.was_archived else "."),
    )
    return redirect("trash:list")


def disconnect_message(attachments: int, sources: int) -> str:
    """Věta o odpojení materiálů v potvrzení; bez napojení prázdná."""

    parts = []
    if attachments:
        word = czech_plural(attachments, "příloha", "přílohy", "příloh")
        parts.append(f"{attachments} {word}")
    if sources:
        word = czech_plural(sources, "zdroj", "zdroje", "zdrojů")
        parts.append(f"{sources} {word}")
    if not parts:
        return ""
    return (
        f"Odpojí se {' a '.join(parts)}. Samotné přílohy a zdroje zůstanou "
        "zachovány v Materiálech."
    )


def empty_trash_message(purged: int, kept: int, health: int = 0) -> str:
    """Česká hláška o výsledku vysypání koše (správné skloňování)."""

    message = _empty_trash_result(purged, kept)
    if health:
        message += (
            f" Zdravotní záznamy ({health}) v koši zůstávají, nelze je "
            "trvale smazat."
        )
    return message


def _empty_trash_result(purged: int, kept: int) -> str:
    if not purged and not kept:
        return "V koši nebylo nic ke smazání."
    if not kept:
        return (
            czech_plural(purged, "Trvale smazána", "Trvale smazány", "Trvale smazáno")
            + f" {purged} "
            + czech_plural(purged, "položka", "položky", "položek")
            + "."
        )
    reasons = (
        czech_plural(kept, "je napojena", "jsou napojeny", "jsou napojeny")
        + " na materiály, ke kterým nemáte přístup"
    )
    if not purged:
        return (
            f"Nic se nesmazalo: {kept} "
            + czech_plural(kept, "položka zůstala", "položky zůstaly", "položek zůstalo")
            + f" v koši ({reasons})."
        )
    return (
        czech_plural(purged, "Trvale smazána", "Trvale smazány", "Trvale smazáno")
        + f" {purged} "
        + czech_plural(purged, "položka", "položky", "položek")
        + f", {kept} "
        + czech_plural(kept, "ponechána", "ponechány", "ponecháno")
        + f" ({reasons})."
    )


@require_http_methods(["GET", "POST"])
def trash_purge(
    request: HttpRequest,
    kind: str,
    pk: int,
) -> HttpResponse:
    """Potvrď a proveď trvalé smazání jedné položky z koše."""

    item = _item_or_404(request, kind, pk, kinds=_PURGE_KIND_SLUGS)
    errors: list[str] = []
    if item.purge_blocked:
        # Server odmítne smazání i při přímém POST; stav se nemění.
        return render(
            request,
            "people/trash_purge_confirm.html",
            {"trash_item": item, "trash_errors": [PURGE_BLOCKED_MESSAGE]},
        )
    if request.method == "POST":
        try:
            if item.kind == TRASH_KIND_EVENT:
                purge_trashed_life_event(event=item.object, actor=request.user)
            elif item.kind in RECORD_KINDS:
                RECORD_KINDS[item.kind].purge(
                    record=item.object,
                    actor=request.user,
                )
            else:
                purge_trashed_relationship(
                    relationship=item.object,
                    actor=request.user,
                )
        except (ObjectDoesNotExist, PermissionDenied) as exc:
            raise Http404("Položka nebyla nalezena.") from exc
        except ValidationError as error:
            errors = _error_messages(error)
        else:
            messages.success(request, "Položka byla trvale smazána.")
            return redirect("trash:list")
    return render(
        request,
        "people/trash_purge_confirm.html",
        {
            "trash_item": item,
            "trash_errors": errors,
            "trash_disconnect_message": disconnect_message(
                item.attachment_count,
                item.source_count,
            ),
        },
    )


@require_http_methods(["GET", "POST"])
def trash_empty(request: HttpRequest) -> HttpResponse:
    """Potvrď a proveď vysypání vlastního koše (i pro admina jen vlastní)."""

    _access_or_404(request)
    own_items = [
        item
        for item in get_trash_items(
            actor=request.user, own_only=True, identities=False
        )
        if item.kind != TRASH_KIND_HEALTH
    ]
    if request.method == "POST":
        purged, kept, health = empty_own_trash(actor=request.user)
        messages.success(request, empty_trash_message(purged, kept, health))
        return redirect("trash:list")
    return render(
        request,
        "people/trash_empty_confirm.html",
        {
            "trash_own_count": len(own_items),
            "trash_own_count_label": (
                f"{len(own_items)} "
                + czech_plural(
                    len(own_items), "položku", "položky", "položek"
                )
            ),
            "trash_own_relative": (
                "kterou" if len(own_items) == 1 else "které"
            ),
            "trash_own_blocked_count": sum(
                1 for item in own_items if item.purge_blocked
            ),
        },
    )
