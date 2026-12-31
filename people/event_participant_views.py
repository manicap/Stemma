"""Správa vedlejších účastníků v detailu události."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from events.forms import EventParticipantForm
from events.life_events import principal_role_code
from events.models import Event, EventParticipant
from events.participant_use_cases import (
    add_event_participant,
    get_event_participant_for_change,
    get_offered_participant_roles,
    remove_event_participant,
    update_event_participant,
)
from events.use_cases import get_person_life_event_for_update

from .event_labels import annotate_event_labels
from .models import Person
from .views import (
    _add_service_errors,
    _can_write_life_event,
    _counterpart_option_label,
    _identity_suffixes,
    _person_browser,
    _person_browser_query_suffix,
    _prepare_accessible_form_errors,
    _render_event_detail,
    _render_person_content,
    _visible_person_page,
)

__all__ = (
    "person_event_participant_add",
    "person_event_participant_edit",
    "person_event_participant_remove",
)

_MISSING = (Person.DoesNotExist, Event.DoesNotExist, EventParticipant.DoesNotExist)


def _require_manager(request: HttpRequest) -> None:
    if not _can_write_life_event(request, permission="events.change_event"):
        raise PermissionDenied("Ke správě účastníků nemáte oprávnění.")


def _render_participant_page(
    request: HttpRequest,
    page: tuple,
    *,
    template_name: str,
    event: Event,
    url_name: str,
    participant: EventParticipant | None = None,
    form: EventParticipantForm | None = None,
) -> HttpResponse:
    presentations, presentation = page
    person = presentation.person
    suffixes = _identity_suffixes(request)
    annotate_event_labels(
        [event], person=person, actor=request.user, suffixes=suffixes
    )
    if form is not None:
        _prepare_accessible_form_errors(form)
    if participant is not None:
        participant.identity_suffix = suffixes.get(participant.person_id, "")
    args = [person.pk, event.pk]
    if participant is not None:
        args.append(participant.pk)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name=template_name,
        context={
            "active_person_tab": "events",
            "selected_event": event,
            "selected_participant": participant,
            "participant_form": form,
            "participant_form_url": reverse(f"people:{url_name}", args=args)
            + _person_browser_query_suffix(_person_browser(request)),
            "form_submitted": request.method == "POST",
        },
    )


def _done(
    request: HttpRequest,
    *,
    person_id: int,
    event_id: int,
    message: str,
) -> HttpResponse:
    target = reverse(
        "people:event-detail", args=(person_id, event_id)
    ) + _person_browser_query_suffix(_person_browser(request))
    if request.headers.get("HX-Request") == "true":
        response = _render_event_detail(
            request, person_id=person_id, event_id=event_id, message=message
        )
        response["HX-Push-Url"] = target
        return response
    messages.success(request, message)
    return redirect(target)


@require_http_methods(["GET", "POST"])
def person_event_participant_add(
    request: HttpRequest,
    person_id: int,
    event_id: int,
) -> HttpResponse:
    """Přidej události vedlejšího účastníka."""

    page = _visible_person_page(request, person_id)
    person = page[1].person
    _require_manager(request)
    try:
        event = get_person_life_event_for_update(
            person=person, event=Event(pk=event_id), actor=request.user
        )
    except _MISSING as exc:
        raise Http404("Událost nebyla nalezena.") from exc
    principals = set(
        event.participants.filter(
            role__code=principal_role_code(event.event_type.code)
        ).values_list("person_id", flat=True)
    )
    form = EventParticipantForm(
        request.POST or None,
        roles=get_offered_participant_roles(event),
        counterpart_labels={
            item.person.pk: _counterpart_option_label(item)
            for item in _person_browser(request).visible_presentations
            if item.person.pk not in principals
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            add_event_participant(
                person=person,
                event=event,
                participant=form.cleaned_data["counterpart"],
                role=form.cleaned_data["role"],
                note=form.cleaned_data["note"],
                actor=request.user,
            )
        except _MISSING as exc:
            raise Http404("Událost nebyla nalezena.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _done(
                request,
                person_id=person_id,
                event_id=event_id,
                message="Účastník byl přidán.",
            )
    return _render_participant_page(
        request,
        page,
        template_name="people/partials/person_event_participant_form.html",
        event=event,
        url_name="event-participant-add",
        form=form,
    )


def _participant_or_404(
    request: HttpRequest,
    person: Person,
    event_id: int,
    participant_id: int,
) -> tuple[Event, EventParticipant]:
    try:
        return get_event_participant_for_change(
            person=person,
            event=Event(pk=event_id),
            participant_id=participant_id,
            actor=request.user,
        )
    except _MISSING as exc:
        raise Http404("Účastník nebyl nalezen.") from exc


@require_http_methods(["GET", "POST"])
def person_event_participant_edit(
    request: HttpRequest,
    person_id: int,
    event_id: int,
    participant_id: int,
) -> HttpResponse:
    """Uprav roli a poznámku vedlejšího účastníka."""

    page = _visible_person_page(request, person_id)
    person = page[1].person
    _require_manager(request)
    event, participant = _participant_or_404(
        request, person, event_id, participant_id
    )
    roles = get_offered_participant_roles(event)
    if not roles.filter(pk=participant.role_id).exists():
        raise Http404("Účastník nebyl nalezen.")
    form = EventParticipantForm(
        request.POST or None,
        roles=roles,
        initial={"role": participant.role_id, "note": participant.note},
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_event_participant(
                person=person,
                event=event,
                participant_id=participant_id,
                role=form.cleaned_data["role"],
                note=form.cleaned_data["note"],
                actor=request.user,
            )
        except _MISSING as exc:
            raise Http404("Účastník nebyl nalezen.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return _done(
                request,
                person_id=person_id,
                event_id=event_id,
                message="Účastník byl upraven.",
            )
    return _render_participant_page(
        request,
        page,
        template_name="people/partials/person_event_participant_form.html",
        event=event,
        url_name="event-participant-edit",
        participant=participant,
        form=form,
    )


@require_http_methods(["GET", "POST"])
def person_event_participant_remove(
    request: HttpRequest,
    person_id: int,
    event_id: int,
    participant_id: int,
) -> HttpResponse:
    """Potvrď a odeber vedlejšího účastníka."""

    page = _visible_person_page(request, person_id)
    person = page[1].person
    _require_manager(request)
    event, participant = _participant_or_404(
        request, person, event_id, participant_id
    )
    if request.method == "POST":
        try:
            remove_event_participant(
                person=person,
                event=event,
                participant_id=participant_id,
                actor=request.user,
            )
        except _MISSING as exc:
            raise Http404("Účastník nebyl nalezen.") from exc
        return _done(
            request,
            person_id=person_id,
            event_id=event_id,
            message="Účastník byl odebrán.",
        )
    return _render_participant_page(
        request,
        page,
        template_name="people/partials/person_event_participant_remove.html",
        event=event,
        url_name="event-participant-remove",
        participant=participant,
    )
