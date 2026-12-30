"""HTTP validace zápisu míst."""

from django import forms
from django.db.models import Q

from common.choices import AccessLevel

from .models import Place, PlaceType
from .place_selectors import get_selectable_places, get_visible_access_levels
from .use_cases import duplicate_place_message

CONFIRM_DUPLICATE_LABEL = "Přesto vytvořit"


def visible_access_choices(actor) -> tuple[tuple[str, str], ...]:
    """Volby přístupu omezené na úrovně, které actor sám vidí."""

    levels = get_visible_access_levels(actor)
    return tuple(
        (value, label)
        for value, label in AccessLevel.choices
        if value in levels
    )


def place_type_queryset(current_id: int | None = None):
    return PlaceType.objects.filter(Q(is_active=True) | Q(pk=current_id))


class PlaceForm(forms.ModelForm):
    """Editovatelné údaje místa; normalizovaný název se nepřijímá."""

    confirm_duplicate = forms.BooleanField(
        label=CONFIRM_DUPLICATE_LABEL,
        required=False,
    )

    class Meta:
        model = Place
        fields = (
            "name",
            "place_type",
            "parent",
            "country",
            "description",
            "latitude",
            "longitude",
            "coordinate_precision_m",
            "access_level",
            "verification_status",
        )
        labels = {
            "name": "Název",
            "place_type": "Typ místa",
            "parent": "Nadřazené místo",
            "country": "Země",
            "description": "Popis",
            "latitude": "Zeměpisná šířka",
            "longitude": "Zeměpisná délka",
            "coordinate_precision_m": "Přesnost souřadnic v metrech",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, actor, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.fields["place_type"].queryset = place_type_queryset(
            self.instance.place_type_id
        )
        self.fields["place_type"].empty_label = "Bez typu"
        self.fields["parent"].queryset = get_selectable_places(
            actor=actor,
            current_place_id=self.instance.parent_id,
        ).exclude(pk=self.instance.pk)
        self.fields["parent"].empty_label = "Bez nadřazeného místa"
        self.fields["access_level"].choices = visible_access_choices(actor)
        if self.instance.pk is not None:
            del self.fields["confirm_duplicate"]

    @property
    def hidden_field_names(self) -> tuple[str, ...]:
        """Potvrzení shody se ukáže až poté, co na ni server upozornil."""

        if "confirm_duplicate" not in self.fields or (
            "confirm_duplicate" in self.errors
            or self["confirm_duplicate"].value()
        ):
            return ()
        return ("confirm_duplicate",)

    def clean(self):
        cleaned = super().clean()
        if (
            "confirm_duplicate" in self.fields
            and cleaned.get("name")
            and not cleaned.get("confirm_duplicate")
        ):
            message = duplicate_place_message(
                actor=self.actor,
                name=cleaned["name"],
            )
            if message:
                self.add_error(
                    "confirm_duplicate",
                    forms.ValidationError(message, code="place_duplicate"),
                )
        return cleaned


class ArchiveReasonForm(forms.Form):
    """Nepovinný důvod archivace."""

    reason = forms.CharField(
        label="Důvod archivace",
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
