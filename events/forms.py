from django import forms

from common.choices import AccessLevel, DatePrecision
from common.permissions import can_view_access_level
from people.models import Person
from places.place_selectors import get_selectable_places

from .life_events import LifeEventKind
from .models import Event, ParticipantRole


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
    # Pole, která šablona zatím nevykreslí (viz SharedLifeEventForm).
    hidden_field_names: tuple[str, ...] = ()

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
        self.fields["place"].queryset = get_selectable_places(
            actor=actor,
            current_place_id=self.instance.place_id,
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


def _set_person_choices(
    field: forms.ModelChoiceField,
    labels: dict[int, str],
) -> None:
    """Nabídni jen předané osoby s popiskem rozlišujícím jmenovce."""

    field.queryset = Person.objects.filter(pk__in=labels).order_by(
        "last_name", "first_name", "pk"
    )
    field.label_from_instance = lambda person: labels.get(
        person.pk, str(person)
    )
    field.widget.attrs["data-relationship-person-select"] = ""


class SharedLifeEventForm(PersonLifeEventForm):
    """Založení společné události: navíc druhý manžel a potvrzení.

    Nabídka osob i text upozornění přicházejí z actor-aware view, takže
    formulář sám o skrytých osobách a událostech nic neví.
    """

    counterpart = forms.ModelChoiceField(
        queryset=Person.objects.none(),
        label="Manžel nebo manželka",
        empty_label="Vyberte osobu",
    )
    confirm_duplicate = forms.BooleanField(
        label="Přesto vytvořit",
        required=False,
    )

    def __init__(
        self,
        *args,
        counterpart_labels: dict[int, str],
        duplicate_message=None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.duplicate_message = duplicate_message
        _set_person_choices(self.fields["counterpart"], counterpart_labels)
        if duplicate_message is None:
            del self.fields["confirm_duplicate"]
        self.order_fields(("counterpart", "confirm_duplicate"))

    @property
    def hidden_field_names(self) -> tuple[str, ...]:
        """Potvrzení se ukáže až po upozornění."""

        if "confirm_duplicate" not in self.fields or (
            "confirm_duplicate" in self.errors
            or self["confirm_duplicate"].value()
        ):
            return ()
        return ("confirm_duplicate",)

    def clean(self):
        cleaned = super().clean()
        spouse = cleaned.get("counterpart")
        if (
            self.duplicate_message is not None
            and spouse is not None
            and not cleaned.get("confirm_duplicate")
        ):
            message = self.duplicate_message(spouse)
            if message:
                self.add_error(
                    "confirm_duplicate",
                    forms.ValidationError(message, code="marriage_duplicate"),
                )
        return cleaned


class EventParticipantForm(forms.Form):
    """Vedlejší účastník události; bez ``counterpart_labels`` osobu nemění."""

    counterpart = forms.ModelChoiceField(
        queryset=Person.objects.none(),
        label="Osoba",
        empty_label="Vyberte osobu",
    )
    role = forms.ModelChoiceField(
        queryset=ParticipantRole.objects.none(),
        label="Role",
        empty_label="Vyberte roli",
    )
    note = forms.CharField(
        label="Poznámka",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Poznámku vidí jen ten, kdo smí účastníky upravovat.",
    )

    def __init__(
        self,
        *args,
        roles,
        counterpart_labels: dict[int, str] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = roles
        if counterpart_labels is None:
            del self.fields["counterpart"]
            return
        _set_person_choices(self.fields["counterpart"], counterpart_labels)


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
