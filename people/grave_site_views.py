"""Přidání a úprava hrobových míst na kartě osoby."""

from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from places.forms import GraveLinkForm, GraveSiteForm, NewGraveSiteForm
from places.grave_selectors import (
    describe_grave_site,
    get_selectable_grave_sites,
    search_selectable_grave_sites,
)
from places.grave_use_cases import (
    GRAVE_LINK_ADD_PERMISSION,
    GRAVE_LINK_CHANGE_PERMISSION,
    GRAVE_SITE_ADD_PERMISSION,
    GRAVE_SITE_CHANGE_PERMISSION,
    create_person_grave_link,
    create_person_grave_site_with_link,
    get_funeral_place_for_grave,
    get_person_grave_link_for_change,
    get_shared_grave_site_for_change,
    update_person_grave_link,
    update_shared_grave_site,
)
from places.models import GraveSite, PersonGraveSite
from places.place_selectors import get_visible_access_levels
from places.services import GraveSiteInput, PersonGraveSiteInput

from .models import Person
from .place_record_cards import GRAVE_LINK_KIND
from .place_record_views import (
    query_suffix,
    record_saved,
    render_record_form,
    require_permission,
)
from .views import (
    _add_service_errors,
    _render_person_content,
    _visible_person_page,
)

_SEARCH_LIMIT = 50
_ADD_DENIED = "K přidání hrobového místa nemáte oprávnění."
_CHANGE_DENIED = "K úpravě hrobového místa nemáte oprávnění."


def _site_input(form: GraveSiteForm) -> GraveSiteInput:
    return GraveSiteInput(
        **{name: form.cleaned_data[name] for name in GraveSiteForm.Meta.fields}
    )


def _link_input(
    form: GraveLinkForm,
    *,
    person: Person,
    grave_site: GraveSite,
) -> PersonGraveSiteInput:
    return PersonGraveSiteInput(
        person=person,
        grave_site=grave_site,
        **{name: form.cleaned_data[name] for name in GraveLinkForm.Meta.fields},
    )


def _grave_note(request: HttpRequest, grave_site: GraveSite) -> str:
    title, lines = describe_grave_site(
        grave_site, get_visible_access_levels(request.user)
    )
    return "Hrobové místo: " + ", ".join((title, *lines))


@require_http_methods(["GET", "POST"])
def person_grave_site_create(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Založ nový hrob a rovnou k němu připoj osobu."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    for permission in (GRAVE_LINK_ADD_PERMISSION, GRAVE_SITE_ADD_PERMISSION):
        require_permission(request, permission, _ADD_DENIED)
    form = NewGraveSiteForm(
        request.POST or None,
        actor=request.user,
        initial={
            "place": get_funeral_place_for_grave(
                person=person, actor=request.user
            )
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            create_person_grave_site_with_link(
                person=person,
                data=_site_input(form),
                role=form.cleaned_data["role"],
                link_note=form.cleaned_data["link_note"],
                new_place=form.new_place,
                actor=request.user,
            )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return record_saved(
                request,
                kind=GRAVE_LINK_KIND,
                person_id=person_id,
                message="Hrobové místo bylo přidáno.",
            )
    return render_record_form(
        request,
        kind=GRAVE_LINK_KIND,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Přidat nový hrob",
        url=GRAVE_LINK_KIND.url("create", person_id),
        notes=(
            "Přístup a ověření se použijí pro hrob i pro vazbu osoby. "
            "Později je lze upravit zvlášť.",
        ),
    )


@require_GET
def person_grave_site_picker(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Vyhledej existující hrob, ke kterému se osoba připojí."""

    presentations, presentation = _visible_person_page(request, person_id)
    require_permission(request, GRAVE_LINK_ADD_PERMISSION, _ADD_DENIED)
    query = request.GET.get("hledat", "")[:200]
    results = search_selectable_grave_sites(actor=request.user, query=query)
    for entry in results[:_SEARCH_LIMIT]:
        entry["url"] = GRAVE_LINK_KIND.url(
            "attach", person_id, entry["grave_site"].pk
        )
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/grave_site_picker.html",
        context={
            "active_person_tab": GRAVE_LINK_KIND.tab,
            "grave_query": query,
            "grave_results": results[:_SEARCH_LIMIT],
            "grave_results_truncated": len(results) > _SEARCH_LIMIT,
            "grave_picker_url": GRAVE_LINK_KIND.url("picker", person_id)
            + query_suffix(request),
            "record_card_url": reverse(
                GRAVE_LINK_KIND.card_url_name, args=(person_id,)
            ),
        },
    )


@require_http_methods(["GET", "POST"])
def person_grave_site_attach(
    request: HttpRequest,
    person_id: int,
    grave_site_id: int,
) -> HttpResponse:
    """Připoj osobu k vybranému existujícímu hrobu."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    require_permission(request, GRAVE_LINK_ADD_PERMISSION, _ADD_DENIED)
    grave_site = (
        get_selectable_grave_sites(actor=request.user)
        .filter(pk=grave_site_id)
        .first()
    )
    if grave_site is None:
        raise Http404("Hrobové místo nebylo nalezeno.")
    form = GraveLinkForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            create_person_grave_link(
                person=person,
                grave_site=grave_site,
                data=_link_input(form, person=person, grave_site=grave_site),
                actor=request.user,
            )
        except (Person.DoesNotExist, GraveSite.DoesNotExist) as exc:
            raise Http404("Hrobové místo nebylo nalezeno.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return record_saved(
                request,
                kind=GRAVE_LINK_KIND,
                person_id=person_id,
                message="Osoba byla připojena k hrobovému místu.",
            )
    return render_record_form(
        request,
        kind=GRAVE_LINK_KIND,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Připojit k existujícímu hrobu",
        url=GRAVE_LINK_KIND.url("attach", person_id, grave_site_id),
        notes=(_grave_note(request, grave_site),),
    )


@require_http_methods(["GET", "POST"])
def person_grave_link_edit(
    request: HttpRequest,
    person_id: int,
    record_id: int,
) -> HttpResponse:
    """Uprav vazbu osoby na hrob; společné údaje hrobu se nemění."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    require_permission(request, GRAVE_LINK_CHANGE_PERMISSION, _CHANGE_DENIED)
    try:
        link = get_person_grave_link_for_change(
            person=person,
            record=PersonGraveSite(pk=record_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, PersonGraveSite.DoesNotExist) as exc:
        raise Http404("Hrobové místo nebylo nalezeno.") from exc
    form = GraveLinkForm(
        request.POST or None, instance=link, actor=request.user
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_person_grave_link(
                person=person,
                link=link,
                data=_link_input(
                    form, person=person, grave_site=link.grave_site
                ),
                actor=request.user,
            )
        except (Person.DoesNotExist, PersonGraveSite.DoesNotExist) as exc:
            raise Http404("Hrobové místo nebylo nalezeno.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return record_saved(
                request,
                kind=GRAVE_LINK_KIND,
                person_id=person_id,
                message="Vazba na hrobové místo byla uložena.",
            )
    return render_record_form(
        request,
        kind=GRAVE_LINK_KIND,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Upravit vazbu na hrob",
        url=GRAVE_LINK_KIND.url("edit", person_id, record_id),
        notes=(_grave_note(request, link.grave_site),),
    )


@require_http_methods(["GET", "POST"])
def person_grave_site_edit(
    request: HttpRequest,
    person_id: int,
    record_id: int,
) -> HttpResponse:
    """Uprav údaje hrobu, které jsou společné všem osobám u něj."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    require_permission(request, GRAVE_SITE_CHANGE_PERMISSION, _CHANGE_DENIED)
    link = PersonGraveSite(pk=record_id)
    form = None
    try:
        grave_site = get_shared_grave_site_for_change(
            person=person, link=link, actor=request.user
        )
        form = GraveSiteForm(
            request.POST or None, instance=grave_site, actor=request.user
        )
        if request.method == "POST" and form.is_valid():
            update_shared_grave_site(
                person=person,
                link=link,
                data=_site_input(form),
                new_place=form.new_place,
                actor=request.user,
            )
            return record_saved(
                request,
                kind=GRAVE_LINK_KIND,
                person_id=person_id,
                message="Hrobové místo bylo uloženo.",
            )
    except (Person.DoesNotExist, PersonGraveSite.DoesNotExist) as exc:
        raise Http404("Hrobové místo nebylo nalezeno.") from exc
    except ValidationError as error:
        if form is None or getattr(error, "code", "") == (
            "shared_grave_restricted"
        ):
            return _render_person_content(
                request,
                presentations=presentations,
                presentation=presentation,
                template_name="people/partials/grave_site_restricted.html",
                context={
                    "active_person_tab": GRAVE_LINK_KIND.tab,
                    "grave_messages": error.messages,
                    "record_card_url": reverse(
                        GRAVE_LINK_KIND.card_url_name, args=(person_id,)
                    ),
                },
            )
        _add_service_errors(form, error)
    return render_record_form(
        request,
        kind=GRAVE_LINK_KIND,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Upravit hrobové místo",
        url=GRAVE_LINK_KIND.url("site-edit", person_id, record_id),
        notes=(
            "Pozor: změna platí pro všechny osoby, které jsou u tohoto "
            "hrobového místa.",
        ),
    )
