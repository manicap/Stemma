"""Jedno textové pole data sdílené všemi formuláři."""

import json

from django import forms
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.urls import reverse

from .choices import DatePrecision
from .date_text import (
    format_partial_date,
    parse_partial_date,
    partial_date_value,
)
from .partial_dates import PartialDateValue

__all__ = (
    "DATE_PART_FIELDS",
    "DATE_TEXT_FIELD",
    "PartialDateFormMixin",
    "PartialDateTextField",
    "range_not_supported_error",
)

DATE_PART_FIELDS = tuple(PartialDateValue.__slots__)
DATE_TEXT_FIELD = "date_text"


def range_not_supported_error(subject: str) -> ValidationError:
    return ValidationError(
        f"{subject or 'Tento údaj'} nemůže být období. Zadejte například "
        "„asi 1872“, slovní zápis patří do Původního zápisu.",
        code="date_range_not_supported",
    )


class PartialDateTextField(forms.CharField):
    """Text data, jehož vyčištěnou hodnotou je ``PartialDateValue``.

    Pod polem server průběžně potvrzuje, jak zápisu rozumí. Potvrzení nic
    neukládá a odesílá jen toto pole, ne celý formulář.
    """

    is_partial_date = True

    def __init__(
        self,
        *,
        supports_range: bool = True,
        subject: str = "",
        **kwargs,
    ) -> None:
        kwargs.setdefault("max_length", 100)
        kwargs.setdefault("required", False)
        kwargs.setdefault("label", "")
        super().__init__(**kwargs)
        self.type_field = ""
        self.range_types: tuple[str, ...] = ()
        self.configure(
            supports_range=supports_range,
            subject=subject,
            label=self.label,
        )

    def configure(
        self,
        *,
        supports_range: bool,
        subject: str = "",
        label: str = "",
        type_field: str = "",
        range_types: tuple[str, ...] = (),
    ) -> None:
        """Nastav podporu období; ``type_field`` je pole s volbou typu."""

        self.supports_range = supports_range
        self.subject = subject
        self.type_field = type_field
        self.range_types = range_types
        self.label = label or (
            "Datum nebo období" if supports_range or range_types else "Datum"
        )

    def clean(self, value) -> PartialDateValue:
        parsed = parse_partial_date(super().clean(value))
        if (
            parsed.date_precision == DatePrecision.RANGE
            and not self.supports_range
        ):
            raise range_not_supported_error(self.subject)
        return parsed

    def prepare_value(self, value):
        if isinstance(value, PartialDateValue):
            return format_partial_date(value)
        return super().prepare_value(value)

    def get_bound_field(self, form, field_name):
        name = form.add_prefix(field_name)
        values = {
            "date_field": name,
            "date_range": "1" if self.supports_range else "0",
            "date_subject": self.subject,
        }
        params = ["csrfmiddlewaretoken", name, *values]
        trigger = "input changed delay:400ms"
        if self.type_field:
            type_name = form.add_prefix(self.type_field)
            values |= {
                "date_type_field": type_name,
                "date_range_types": " ".join(self.range_types),
            }
            params += [type_name, "date_type_field", "date_range_types"]
            trigger += f", change from:#id_{type_name}"
        preview_id = f"id_{name}-preview"
        self.widget.attrs.update(
            {
                "autocomplete": "off",
                "hx-post": reverse("common:date-preview"),
                "hx-trigger": trigger,
                "hx-target": f"#{preview_id}",
                "hx-swap": "innerHTML",
                "hx-params": ",".join(params),
                "hx-vals": json.dumps(values),
                # Novější text ruší starší nedokončený dotaz.
                "hx-sync": "this:replace",
                "hx-indicator": f"#{preview_id}",
                "hx-disabled-elt": "unset",
            }
        )
        self.widget.attrs.setdefault("aria-describedby", preview_id)
        return super().get_bound_field(form, field_name)


class PartialDateFormMixin(forms.Form):
    """Nahrazuje osm polí data modelového formuláře jedním.

    Potomek může v ``__init__`` upřesnit podporu období přes ``date_field``.
    Vyčištěná data dál obsahují jednotlivé části data, takže je views předají
    službám beze změny.
    """

    date_text = PartialDateTextField()

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.initial.setdefault(
            DATE_TEXT_FIELD, partial_date_value(self.instance)
        )

    @property
    def date_field(self) -> PartialDateTextField:
        return self.fields[DATE_TEXT_FIELD]

    def clean(self):
        cleaned = super().clean()
        cleaned = self.cleaned_data if cleaned is None else cleaned
        value = cleaned.get(DATE_TEXT_FIELD)
        if value is not None:
            for name in DATE_PART_FIELDS:
                cleaned[name] = getattr(value, name)
                # Model ověřuje právě zadané datum, ne uložené.
                setattr(self.instance, name, cleaned[name])
        return cleaned

    def add_error(self, field, error) -> None:
        """Chyba kterékoli části data patří k jedinému viditelnému poli."""

        if field in DATE_PART_FIELDS:
            field = DATE_TEXT_FIELD
        elif field is None and hasattr(error, "error_dict"):
            merged: dict[str, list[ValidationError]] = {}
            for name, items in error.error_dict.items():
                target = DATE_TEXT_FIELD if name in DATE_PART_FIELDS else name
                if target != NON_FIELD_ERRORS and target not in self.fields:
                    target = NON_FIELD_ERRORS
                merged.setdefault(target, []).extend(items)
            error = ValidationError(merged)
        super().add_error(field, error)
