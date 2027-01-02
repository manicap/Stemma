"""Vytvoření a úprava bydliště na kartě osoby."""

from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.views.decorators.http import require_http_methods

from common.date_fields import DATE_PART_FIELDS
from places.forms import ResidenceForm
from places.models import Residence
from places.place_selectors import RESIDENCE_CHANGE_PERMISSION
from places.residence_use_cases import (
    RESIDENCE_ADD_PERMISSION,
    create_person_residence,
    get_person_residence_for_change,
    update_person_residence,
)
from places.services import ResidenceInput

from .models import Person
from .place_record_cards import RESIDENCE_KIND
from .place_record_views import (
    record_saved,
    render_record_form,
    require_permission,
)
from .views import _add_service_errors, _visible_person_page


def _input_from_form(form: ResidenceForm, person: Person) -> ResidenceInput:
    return ResidenceInput(
        person=person,
        **{
            name: form.cleaned_data[name]
            for name in (*ResidenceForm.Meta.fields, *DATE_PART_FIELDS)
        },
    )


@require_http_methods(["GET", "POST"])
def person_residence_create(
    request: HttpRequest,
    person_id: int,
) -> HttpResponse:
    """Přidej osobě bydliště."""

    presentations, presentation = _visible_person_page(request, person_id)
    require_permission(
        request,
        RESIDENCE_ADD_PERMISSION,
        "K přidání bydliště nemáte oprávnění.",
    )
    form = ResidenceForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            create_person_residence(
                person=presentation.person,
                data=_input_from_form(form, presentation.person),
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
                kind=RESIDENCE_KIND,
                person_id=person_id,
                message="Bydliště bylo přidáno.",
            )
    return render_record_form(
        request,
        kind=RESIDENCE_KIND,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Přidat bydliště",
        url=RESIDENCE_KIND.url("create", person_id),
    )


@require_http_methods(["GET", "POST"])
def person_residence_edit(
    request: HttpRequest,
    person_id: int,
    record_id: int,
) -> HttpResponse:
    """Uprav aktivní bydliště osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    require_permission(
        request,
        RESIDENCE_CHANGE_PERMISSION,
        "K úpravě bydliště nemáte oprávnění.",
    )
    try:
        residence = get_person_residence_for_change(
            person=presentation.person,
            residence=Residence(pk=record_id),
            actor=request.user,
        )
    except (Person.DoesNotExist, Residence.DoesNotExist) as exc:
        raise Http404("Bydliště nebylo nalezeno.") from exc
    form = ResidenceForm(
        request.POST or None,
        instance=residence,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_person_residence(
                person=presentation.person,
                residence=residence,
                data=_input_from_form(form, presentation.person),
                new_place=form.new_place,
                actor=request.user,
            )
        except (Person.DoesNotExist, Residence.DoesNotExist) as exc:
            raise Http404("Bydliště nebylo nalezeno.") from exc
        except ValidationError as error:
            _add_service_errors(form, error)
        else:
            return record_saved(
                request,
                kind=RESIDENCE_KIND,
                person_id=person_id,
                message="Bydliště bylo uloženo.",
            )
    return render_record_form(
        request,
        kind=RESIDENCE_KIND,
        presentations=presentations,
        presentation=presentation,
        form=form,
        title="Upravit bydliště",
        url=RESIDENCE_KIND.url("edit", person_id, record_id),
    )
