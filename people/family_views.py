"""Rychlé přidání příbuzného z karty osoby."""

from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.choices import Gender

from .family_forms import NewRelativeForm
from .family_use_cases import (
    FAMILY_KINDS,
    NewRelativeInput,
    create_relative,
    find_visible_namesakes,
    get_visible_biological_parents,
    get_visible_partners,
)
from .identity import life_years_text
from .models import Person
from .services import PersonInput
from .views import (
    _add_service_errors,
    _can_write_life_event,
    _counterpart_option_label,
    _current_actor_with_permission,
    _person_browser,
    _person_browser_query_suffix,
    _prepare_accessible_form_errors,
    _refreshed_person_page,
    _render_person_card,
    _render_person_content,
    _visible_person_page,
)

__all__ = (
    "FAMILY_TITLES",
    "can_add_new_relative",
    "existing_relative_url",
    "family_switch",
    "new_relative_url",
    "person_family_create",
    "preselected_person_id",
)

FAMILY_TITLES = {
    "mother": "Přidat matku",
    "father": "Přidat otce",
    "child": "Přidat dítě",
    "spouse": "Přidat manžela nebo manželku",
    "sibling": "Přidat sourozence",
}
_EXISTING_URL_NAMES = {
    "mother": "relationship-create-parent",
    "father": "relationship-create-parent",
    "child": "relationship-create-child",
    "spouse": "marriage-create",
    "sibling": "relationship-create-sibling",
}
# U dítěte a sourozence se obvykle zapisuje několik osob po sobě.
_REPEATED_KINDS = ("child", "sibling")
_OPTIONAL_FIELDS = (
    "birth_surname",
    "birth_date",
    "place",
    "new_place_name",
    "new_place_type",
    "death_date",
    "marriage_date",
)


def _with_query(request: HttpRequest, url: str, **values: object) -> str:
    suffix = _person_browser_query_suffix(_person_browser(request))
    extra = urlencode(values, doseq=True)
    if not extra:
        return url + suffix
    return f"{url}{suffix}{'&' if suffix else '?'}{extra}"


def new_relative_url(
    request: HttpRequest, person: Person, kind: str, **values: object
) -> str:
    return _with_query(
        request,
        reverse(f"people:family-{kind}", args=(person.pk,)),
        **values,
    )


def existing_relative_url(
    request: HttpRequest, person: Person, kind: str, **values: object
) -> str:
    """Dosavadní formulář vztahu nebo sňatku s přepínačem zpět."""

    return _with_query(
        request,
        reverse(f"people:{_EXISTING_URL_NAMES[kind]}", args=(person.pk,)),
        rodina=kind,
        **values,
    )


def can_add_new_relative(request: HttpRequest, kind: str) -> bool:
    """Smí uživatel založit osobu i to, co ji s prohlíženou osobou spojí?"""

    if _current_actor_with_permission(request, "people.add_person") is None:
        return False
    if kind == "spouse":
        return _can_write_life_event(request, permission="events.add_event")
    return (
        _current_actor_with_permission(request, "people.add_relationship")
        is not None
    )


def family_switch(
    request: HttpRequest,
    person: Person,
    *,
    new_kind: str = "",
) -> dict[str, str] | None:
    """Volba Nová osoba / Vybrat existující nad formulářem."""

    kind = new_kind or request.GET.get("rodina", "")
    if kind not in FAMILY_KINDS or not can_add_new_relative(request, kind):
        return None
    return {
        "active": "new" if new_kind else "existing",
        "new_url": new_relative_url(request, person, kind),
        "existing_url": existing_relative_url(request, person, kind),
    }


def preselected_person_id(request: HttpRequest, allowed) -> int | None:
    """Osoba vybraná z nabídky možných shod; neznámou hodnotu ignoruj."""

    value = request.GET.get("vybrat", "")
    if value.isascii() and value.isdigit() and int(value) in allowed:
        return int(value)
    return None


def _relative_labels(request: HttpRequest, people) -> dict[int, str]:
    labels = {
        item.person.pk: _counterpart_option_label(item)
        for item in _person_browser(request).visible_presentations
    }
    return {person.pk: labels.get(person.pk, str(person)) for person in people}


def _initial(
    request: HttpRequest,
    person: Person,
    kind: str,
    relatives: dict[int, str],
) -> dict[str, object]:
    if kind == "mother":
        return {"gender": Gender.FEMALE}
    if kind == "father":
        surname = person.last_name if person.gender == Gender.MALE else ""
        return {"gender": Gender.MALE, "last_name": surname}
    # Výběr z předchozího uložení („Uložit a přidat další“).
    kept = [
        pk for pk in relatives if str(pk) in request.GET.getlist("rodic")
    ]
    if kind == "child":
        if "rodic" in request.GET:
            return {"other_parent": kept[0] if kept else None}
        return {
            "other_parent": next(iter(relatives))
            if len(relatives) == 1
            else None
        }
    if kind == "sibling":
        return {"shared_parents": kept or list(relatives)}
    return {}


def _input_from_form(form: NewRelativeForm) -> NewRelativeInput:
    values = form.cleaned_data
    return NewRelativeInput(
        person=PersonInput(
            category=values["category"],
            gender=values["gender"],
            first_name=values["first_name"],
            last_name=values["last_name"],
            notes=values["notes"],
            access_level=values["access_level"],
        ),
        birth_surname=values.get("birth_surname", ""),
        birth_date=values.get("birth_date"),
        birth_place=values.get("place"),
        new_birth_place=form.new_place,
        death_date=values.get("death_date"),
        marriage_date=values.get("marriage_date"),
        other_parent=values.get("other_parent"),
        shared_parents=tuple(values.get("shared_parents", ())),
        confirm_match=values["confirm_match"],
    )


def _full_name(person: Person) -> str:
    return f"{person.first_name} {person.last_name}".strip()


def _matches(
    request: HttpRequest, person: Person, kind: str, form: NewRelativeForm
) -> list[dict[str, str]]:
    if "confirm_match" not in form.errors:
        return []
    facts = {
        item.person.pk: item
        for item in _person_browser(request).visible_presentations
    }
    return [
        {
            "name": _full_name(match),
            "years": life_years_text(facts[match.pk].facts),
            "url": existing_relative_url(
                request, person, kind, vybrat=match.pk
            ),
        }
        for match in find_visible_namesakes(
            actor=request.user,
            first_name=form.cleaned_data.get("first_name", ""),
            last_name=form.cleaned_data.get("last_name", ""),
            exclude=person,
        )
        if match.pk in facts
    ]


def _saved_card(
    request: HttpRequest,
    *,
    person_id: int,
    message: str,
    url_name: str,
    section: str = "",
) -> HttpResponse:
    target = _with_query(request, reverse(url_name, args=(person_id,)))
    if request.headers.get("HX-Request") != "true":
        messages.success(request, message)
        return redirect(target)
    presentations, presentation = _refreshed_person_page(
        request, person_id=person_id
    )
    response = _render_person_card(
        request,
        presentations=presentations,
        presentation=presentation,
        section=section,
        message=message,
    )
    response["HX-Push-Url"] = target
    return response


@require_http_methods(["GET", "POST"])
def person_family_create(
    request: HttpRequest,
    person_id: int,
    kind: str,
) -> HttpResponse:
    """Založ novou osobu rovnou jako příbuzného prohlížené osoby."""

    presentations, presentation = _visible_person_page(request, person_id)
    person = presentation.person
    if not can_add_new_relative(request, kind):
        raise PermissionDenied("K přidání nové osoby nemáte oprávnění.")
    if person.archived_at is not None or person.deleted_at is not None:
        raise Http404("Osoba nebyla nalezena.")
    relatives: dict[int, str] = {}
    if kind in _REPEATED_KINDS:
        find = (
            get_visible_partners
            if kind == "child"
            else get_visible_biological_parents
        )
        relatives = _relative_labels(
            request, find(person=person, actor=request.user)
        )

    def build(data=None, initial=None) -> NewRelativeForm:
        return NewRelativeForm(
            data,
            actor=request.user,
            kind=kind,
            can_add_events=_can_write_life_event(
                request, permission="events.add_event"
            ),
            can_add_names=_current_actor_with_permission(
                request, "people.add_personname"
            )
            is not None,
            relatives=relatives,
            son_surname=person.last_name
            if kind == "child" and person.gender == Gender.MALE
            else "",
            initial=initial
            or _initial(request, person, kind, relatives),
        )

    form = build(request.POST or None)
    message = ""
    if request.method == "POST":
        if any(
            request.POST.get(name, "").strip()
            for name in _OPTIONAL_FIELDS
            if name not in form.fields
        ):
            raise PermissionDenied("K zápisu těchto údajů nemáte oprávnění.")
        if form.is_valid():
            try:
                relative = create_relative(
                    person=person,
                    kind=kind,
                    data=_input_from_form(form),
                    actor=request.user,
                )
            except Person.DoesNotExist as exc:
                raise Http404("Osoba nebyla nalezena.") from exc
            except ValidationError as error:
                _add_service_errors(form, error)
            else:
                message = f"Uloženo: {_full_name(relative)}."
                action = request.POST.get("dalsi", "")
                if action == "karta":
                    return _saved_card(
                        request,
                        person_id=relative.pk,
                        message=message,
                        url_name="people:detail",
                    )
                if action != "znovu" or kind not in _REPEATED_KINDS:
                    return _saved_card(
                        request,
                        person_id=person.pk,
                        message=message,
                        url_name="people:relationships",
                        section="family",
                    )
                values = form.cleaned_data
                parent = values.get("other_parent")
                kept = [item.pk for item in values.get("shared_parents", ())]
                if request.headers.get("HX-Request") != "true":
                    messages.success(request, message)
                    if kind == "child" and relatives:
                        kept = [parent.pk if parent else ""]
                    return redirect(
                        new_relative_url(request, person, kind, rodic=kept)
                    )
                presentations, presentation = _refreshed_person_page(
                    request, person_id=person.pk
                )
                form = build(
                    initial={"other_parent": parent, "shared_parents": kept}
                )

    _prepare_accessible_form_errors(form)
    return _render_person_content(
        request,
        presentations=presentations,
        presentation=presentation,
        template_name="people/partials/family_new_person.html",
        context={
            "relative_form": form,
            "relative_form_title": FAMILY_TITLES[kind],
            "relative_form_url": new_relative_url(request, person, kind),
            "relative_matches": _matches(request, person, kind, form),
            "relative_is_repeated": kind in _REPEATED_KINDS,
            "relative_message": message,
            "family_switch": family_switch(request, person, new_kind=kind),
            # Po „Uložit a přidat další“ se obnoví i karta pod panelem.
            "refresh_card": bool(message),
            "form_submitted": request.method == "POST" and not message,
        },
    )
