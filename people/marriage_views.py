"""Založení společné události manželů (sňatek, rozvod) z karty osoby."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from events.forms import SharedLifeEventForm
from events.life_events import get_life_event_kind
from events.marriage_use_cases import (
    create_person_divorce,
    create_person_marriage,
    duplicate_marriage_message,
    get_married_people,
)
from events.models import Event

from .family_views import preselected_person_id
from .models import Person
from .views import (
    _add_service_errors,
    _can_write_life_event,
    _counterpart_option_label,
    _life_event_input_from_form,
    _life_event_type_or_404,
    _person_browser,
    _person_browser_query_suffix,
    _refreshed_person_page,
    _render_life_event_form,
    _render_person_content,
    _render_person_events,
    _visible_person_page,
)

__all__ = ("person_shared_event_create",)


def _saved_response(
    request: HttpRequest,
    *,
    person_id: int,
    message: str,
) -> HttpResponse:
    presentations, presentation = _refreshed_person_page(
        request, person_id=person_id
    )
    target = reverse(
        "people:events", args=(person_id,)
    ) + _person_browser_query_suffix(_person_browser(request))
    if request.headers.get("HX-Request") == "true":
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


@require_http_methods(["GET", "POST"])
def person_shared_event_create(
    request: HttpRequest,
    person_id: int,
    event_type_code: str,
) -> HttpResponse:
    """Zapiš sňatek nebo rozvod najednou s oběma manžely."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    if not _can_write_life_event(request, permission="events.add_event"):
        raise PermissionDenied("K vytvoření této události nemáte oprávnění.")
    event_type = _life_event_type_or_404(event_type_code)
    is_divorce = event_type_code == "divorce"
    candidates = {
        item.person.pk: _counterpart_option_label(item)
        for item in _person_browser(request).visible_presentations
        if item.person.pk != person.pk
    }
    initial = {}
    if is_divorce:
        married = get_married_people(person=person, actor=request.user)
        if not married:
            return _render_person_content(
                request,
                presentations=presentations,
                presentation=presentation,
                template_name="people/partials/person_divorce_unavailable.html",
                context={},
            )
        candidates = {
            facts.spouse.pk: candidates[facts.spouse.pk] for facts in married
        }
        current = [facts.spouse.pk for facts in married if not facts.is_former]
        if len(current) == 1:
            initial["counterpart"] = current[0]
    else:
        initial["counterpart"] = preselected_person_id(request, candidates)
    form = SharedLifeEventForm(
        request.POST or None,
        instance=Event(
            event_type=event_type,
            access_level=event_type.default_access_level,
            show_in_overview=event_type.default_show_in_overview,
        ),
        initial=initial,
        actor=request.user,
        kind=get_life_event_kind(event_type_code),
        counterpart_labels=candidates,
        duplicate_message=None
        if is_divorce
        else lambda spouse: duplicate_marriage_message(
            person=person, spouse=spouse, actor=request.user
        ),
    )
    if request.method == "POST" and form.is_valid():
        values = {
            "person": person,
            "spouse": form.cleaned_data["counterpart"],
            "data": _life_event_input_from_form(
                form=form, event_type=event_type
            ),
            "actor": request.user,
        }
        try:
            if is_divorce:
                create_person_divorce(**values)
            else:
                create_person_marriage(
                    **values,
                    confirm_duplicate=form.cleaned_data["confirm_duplicate"],
                )
        except Person.DoesNotExist as exc:
            raise Http404("Osoba nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            name = "Rozvod" if is_divorce else "Sňatek"
            return _saved_response(
                request,
                person_id=person_id,
                message=f"{name} byl uložen u obou manželů.",
            )
    return _render_life_event_form(
        request,
        presentations=presentations,
        presentation=presentation,
        form=form,
        event_type_code=event_type_code,
        mode="create",
    )
