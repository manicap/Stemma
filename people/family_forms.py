"""HTTP validace rychlého přidání příbuzného."""

from django import forms

from common.choices import Gender
from common.date_fields import PartialDateTextField
from events.models import EventType
from places.forms import CONFIRM_DUPLICATE_LABEL, PlaceChoiceMixin

from .family_use_cases import BIRTH_NAME_CODE
from .forms import PersonCreateForm
from .models import NameType, Person, PersonName

__all__ = ("NewRelativeForm",)

_DATE_FIELDS = {
    "birth_date": ("birth", "Narození"),
    "death_date": ("death", "Úmrtí"),
    "marriage_date": ("marriage", "Datum sňatku"),
}


class NewRelativeForm(PlaceChoiceMixin, PersonCreateForm):
    """Nová osoba s vazbou a volitelnými údaji o narození a úmrtí.

    Pole, na která uživatel nemá oprávnění nebo která k druhu příbuzného
    nepatří, formulář vůbec nemá.
    """

    birth_surname = forms.CharField(
        label="Rodné příjmení",
        max_length=PersonName._meta.get_field("value").max_length,
        required=False,
    )
    birth_date = PartialDateTextField()
    place = forms.ModelChoiceField(
        queryset=None, label="Místo narození", required=False
    )
    death_date = PartialDateTextField()
    marriage_date = PartialDateTextField()
    other_parent = forms.ModelChoiceField(
        queryset=Person.objects.none(),
        label="Druhý rodič",
        required=False,
        empty_label="Neuvádět",
    )
    shared_parents = forms.ModelMultipleChoiceField(
        queryset=Person.objects.none(),
        label="Společní rodiče",
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "required": "Vyberte alespoň jednoho společného rodiče."
        },
    )
    confirm_match = forms.BooleanField(
        label=CONFIRM_DUPLICATE_LABEL, required=False
    )

    field_order = (
        "confirm_match",
        "first_name",
        "last_name",
        "birth_surname",
        "gender",
        "marriage_date",
        "other_parent",
        "shared_parents",
        "birth_date",
        "death_date",
        "place",
        "new_place_name",
        "new_place_type",
        "confirm_duplicate",
    )
    more_fields = ("category", "notes", "access_level")

    class Meta(PersonCreateForm.Meta):
        fields = (
            "first_name",
            "last_name",
            "gender",
            "category",
            "notes",
            "access_level",
        )

    def __init__(
        self,
        *args,
        actor,
        kind: str,
        can_add_events: bool,
        can_add_names: bool,
        relatives: dict[int, str],
        son_surname: str = "",
        **kwargs,
    ) -> None:
        super().__init__(*args, actor=actor, **kwargs)
        self.setup_place_choice(actor=actor)
        types = {
            item.code: item
            for item in EventType.objects.filter(
                code__in=[code for code, _ in _DATE_FIELDS.values()],
                is_system=True,
                is_active=True,
            )
            if can_add_events
        }
        for name, (code, label) in _DATE_FIELDS.items():
            if code not in types or (
                name == "marriage_date" and kind != "spouse"
            ):
                del self.fields[name]
                continue
            self.fields[name].configure(
                supports_range=types[code].supports_date_range,
                subject=types[code].name,
                label=label,
            )
        if "birth_date" not in self.fields:
            for name in ("place", *self.NEW_PLACE_FIELDS):
                self.fields.pop(name, None)
        if not (
            can_add_names
            and NameType.objects.filter(
                code=BIRTH_NAME_CODE, is_active=True
            ).exists()
        ):
            del self.fields["birth_surname"]
        for name, used_by in (
            ("other_parent", "child"),
            ("shared_parents", "sibling"),
        ):
            if kind != used_by or not relatives:
                del self.fields[name]
                continue
            field = self.fields[name]
            field.queryset = Person.objects.filter(pk__in=relatives).order_by(
                "last_name", "first_name", "pk"
            )
            field.label_from_instance = lambda person: relatives.get(
                person.pk, str(person)
            )
        if son_surname:
            # Příjmení synovi doplní prohlížeč, až když se zvolí muž.
            self.fields["gender"].widget.attrs |= {
                "data-son-gender": Gender.MALE.value,
                "data-son-surname": son_surname,
            }

    @property
    def hidden_field_names(self) -> tuple[str, ...]:
        """Obě potvrzení se ukážou až po upozornění."""

        names = super().hidden_field_names
        if (
            "confirm_match" in self.errors
            or self["confirm_match"].value()
        ):
            return names
        return (*names, "confirm_match")

    def clean(self):
        return self.clean_place_choice(super().clean())
