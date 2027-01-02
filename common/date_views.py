"""Průběžné potvrzení data ve formulářích."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .date_fields import PartialDateTextField
from .date_text import describe_partial_date

__all__ = ("date_preview",)


@never_cache
@require_POST
def date_preview(request: HttpRequest) -> HttpResponse:
    """Ukaž, jak Stemma rozumí zadanému datu. Nic neukládá ani nenačítá.

    Podporu období sem předává formulář jen pro toto potvrzení; při uložení
    ji server určí znovu ze skutečného typu záznamu.
    """

    if not request.user.is_authenticated:
        raise PermissionDenied("Potvrzení data je jen pro přihlášené.")
    values = request.POST
    text = values.get(values.get("date_field", ""), "")
    supports_range = values.get("date_range") == "1"
    type_field = values.get("date_type_field")
    if type_field and values.get(type_field):
        supports_range = (
            values[type_field] in values.get("date_range_types", "").split()
        )
    field = PartialDateTextField(
        supports_range=supports_range,
        subject=values.get("date_subject", "")[:100],
    )
    context: dict[str, object] = {}
    if text.strip():
        try:
            context["description"] = describe_partial_date(field.clean(text))
        except ValidationError as error:
            context["error"] = " ".join(error.messages)
    return render(request, "common/partials/date_preview.html", context)
