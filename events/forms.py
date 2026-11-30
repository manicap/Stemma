from django import forms

from common.choices import AccessLevel, DatePrecision
from common.permissions import can_view_access_level
from places.models import Place

from .life_events import LifeEventKind
from .models import Event


class PersonLifeEventForm(forms.ModelForm):
    """HTTP validation for the editable life event snapshot."""

    class Meta:
        model = Event
        fields = (
            "date_precision",
            "date_qualifier",
            "start_year",
            "start_month",
            "start_day",
            "end_year",
            "end_month",
            "end_day",
            "original_date_text",
            "date_note",
            "place",
            "location_detail",
            "title",
            "description",
            "access_level",
            "verification_status",
        )
        labels = {
            "date_precision": "Přesnost data",
            "date_qualifier": "Upřesnění data",
            "start_year": "Rok",
            "start_month": "Měsíc",
            "start_day": "Den",
            "end_year": "Konec – rok",
            "end_month": "Konec – měsíc",
            "end_day": "Konec – den",
            "original_date_text": "Původní zápis data",
            "date_note": "Poznámka k datu",
            "place": "Strukturované místo",
            "location_detail": "Lokalizační detail",
            "title": "Název",
            "description": "Popis nebo poznámka",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {
            "date_note": forms.Textarea(attrs={"rows": 3}),
            "description": forms.Textarea(attrs={"rows": 5}),
            "start_year": forms.NumberInput(attrs={"min": 1, "max": 9999}),
            "start_month": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "start_day": forms.NumberInput(attrs={"min": 1, "max": 31}),
            "end_year": forms.NumberInput(attrs={"min": 1, "max": 9999}),
            "end_month": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "end_day": forms.NumberInput(attrs={"min": 1, "max": 31}),
        }

    _END_FIELDS = ("end_year", "end_month", "end_day")

    def __init__(self, *args, actor, kind: LifeEventKind, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.supports_date_range = bool(
            self.instance.event_type.supports_date_range
        )
        self.fields["title"].required = kind.title_required
        self.fields["title"].label = kind.title_label
        visible_levels = tuple(
            value
            for value in AccessLevel.values
            if can_view_access_level(actor=actor, access_level=value)
        )
        self.fields["access_level"].choices = tuple(
            (value, label)
            for value, label in AccessLevel.choices
            if value in visible_levels
        )
        self.fields["date_precision"].choices = tuple(
            (value, label)
            for value, label in DatePrecision.choices
            if value != DatePrecision.RANGE or self.supports_date_range
        )
        if not self.supports_date_range:
            for name in self._END_FIELDS:
                del self.fields[name]
        self.fields["place"].queryset = Place.objects.filter(
            access_level__in=visible_levels,
            archived_at__isnull=True,
            deleted_at__isnull=True,
        )
        self.fields["place"].empty_label = "Bez strukturovaného místa"

    def clean(self):
        cleaned = super().clean()
        if (
            self.supports_date_range
            and cleaned.get("date_precision") != DatePrecision.RANGE
        ):
            for name in self._END_FIELDS:
                cleaned[name] = None
        return cleaned


class EventArchiveForm(forms.Form):
    """Transportní formulář volitelného důvodu archivace události."""

    reason = forms.CharField(
        label="Důvod archivace",
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class EventTrashForm(forms.Form):
    """Transportní formulář volitelného důvodu smazání (přesunu do koše)."""

    reason = forms.CharField(
        label="Důvod smazání",
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class EventRestoreForm(forms.Form):
    """Prázdný potvrzovací formulář obnovy archivované události."""
