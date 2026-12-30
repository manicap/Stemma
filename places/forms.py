"""HTTP validace zápisu míst."""

from django import forms
from django.db.models import Q

from common.choices import AccessLevel

from .models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Place,
    PlaceType,
    Residence,
    ResidenceType,
)
from .place_selectors import (
    actor_has_permission,
    get_selectable_places,
    get_visible_access_levels,
)
from .use_cases import (
    PLACE_ADD_PERMISSION,
    NewPlaceInput,
    duplicate_place_message,
    place_option_label,
)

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


class ConfirmDuplicateMixin:
    """Potvrzení shodného názvu místa, ukázané až po upozornění."""

    @property
    def hidden_field_names(self) -> tuple[str, ...]:
        if "confirm_duplicate" not in self.fields or (
            "confirm_duplicate" in self.errors
            or self["confirm_duplicate"].value()
        ):
            return ()
        return ("confirm_duplicate",)

    def _check_duplicate(self, name: str, cleaned: dict) -> None:
        if not name or cleaned.get("confirm_duplicate"):
            return
        message = duplicate_place_message(actor=self.actor, name=name)
        if message:
            self.add_error(
                "confirm_duplicate",
                forms.ValidationError(message, code="place_duplicate"),
            )


class PlaceForm(ConfirmDuplicateMixin, forms.ModelForm):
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

    def clean(self):
        cleaned = super().clean()
        if "confirm_duplicate" in self.fields:
            self._check_duplicate(cleaned.get("name"), cleaned)
        return cleaned


class RecordWithPlaceForm(ConfirmDuplicateMixin, forms.ModelForm):
    """Záznam s místem: výběr ze seznamu, nebo název a typ nového místa."""

    new_place_name = forms.CharField(
        label="Nebo název nového místa",
        max_length=255,
        required=False,
    )
    new_place_type = forms.ModelChoiceField(
        queryset=PlaceType.objects.none(),
        label="Typ nového místa",
        required=False,
        empty_label="Vyberte typ",
    )
    confirm_duplicate = forms.BooleanField(
        label=CONFIRM_DUPLICATE_LABEL,
        required=False,
    )

    _NEW_PLACE_FIELDS = (
        "new_place_name",
        "new_place_type",
        "confirm_duplicate",
    )

    def __init__(self, *args, actor, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.actor = actor
        place = self.fields["place"]
        place.queryset = get_selectable_places(
            actor=actor,
            current_place_id=self.instance.place_id,
        )
        place.empty_label = "Bez místa ze seznamu"
        place.label_from_instance = place_option_label
        self.fields["access_level"].choices = visible_access_choices(actor)
        if actor_has_permission(actor=actor, permission=PLACE_ADD_PERMISSION):
            self.fields["new_place_type"].queryset = place_type_queryset()
        else:
            for name in self._NEW_PLACE_FIELDS:
                del self.fields[name]

    def _post_clean(self) -> None:
        """Model validuje až služba, protože nové místo ještě neexistuje."""

    @property
    def new_place(self) -> NewPlaceInput | None:
        name = self.cleaned_data.get("new_place_name")
        if not name:
            return None
        return NewPlaceInput(
            name=name,
            place_type=self.cleaned_data["new_place_type"],
            confirm_duplicate=self.cleaned_data["confirm_duplicate"],
        )

    def clean(self):
        cleaned = super().clean()
        name = cleaned.get("new_place_name")
        place_type = cleaned.get("new_place_type")
        if name and cleaned.get("place"):
            self.add_error(
                "new_place_name",
                "Vyberte místo ze seznamu, nebo zadejte nové, ne obojí.",
            )
        elif name:
            if not place_type and "new_place_type" not in self.errors:
                self.add_error("new_place_type", "Vyberte typ nového místa.")
            self._check_duplicate(name, cleaned)
        elif place_type:
            self.add_error("new_place_name", "Zadejte název nového místa.")
        return cleaned


def _active_or_current(queryset, current_id: int | None):
    """Aktivní hodnoty číselníku a hodnota, kterou záznam už má."""

    return queryset.filter(Q(is_active=True) | Q(pk=current_id))


class ResidenceForm(RecordWithPlaceForm):
    """Editovatelné údaje bydliště; osobu určuje URL."""

    class Meta:
        model = Residence
        fields = (
            "residence_type",
            "place",
            "address_text",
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
            "note",
            "access_level",
            "verification_status",
        )
        labels = {
            "residence_type": "Typ bydliště",
            "place": "Místo ze seznamu",
            "address_text": "Adresa nebo lokalita",
            "date_precision": "Přesnost data",
            "date_qualifier": "Upřesnění data",
            "start_year": "Od – rok",
            "start_month": "Od – měsíc",
            "start_day": "Od – den",
            "end_year": "Do – rok",
            "end_month": "Do – měsíc",
            "end_day": "Do – den",
            "original_date_text": "Původní zápis data",
            "date_note": "Poznámka k datu",
            "note": "Poznámka",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {
            "date_note": forms.Textarea(attrs={"rows": 2}),
            "note": forms.Textarea(attrs={"rows": 4}),
            "start_year": forms.NumberInput(attrs={"min": 1, "max": 9999}),
            "start_month": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "start_day": forms.NumberInput(attrs={"min": 1, "max": 31}),
            "end_year": forms.NumberInput(attrs={"min": 1, "max": 9999}),
            "end_month": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "end_day": forms.NumberInput(attrs={"min": 1, "max": 31}),
        }

    field_order = (
        "residence_type",
        "place",
        "new_place_name",
        "new_place_type",
        "confirm_duplicate",
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["residence_type"].queryset = _active_or_current(
            ResidenceType.objects, self.instance.residence_type_id
        )
        self.fields["residence_type"].empty_label = "Vyberte typ"


class ArchiveReasonForm(forms.Form):
    """Nepovinný důvod archivace."""

    reason = forms.CharField(
        label="Důvod archivace",
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class GraveSiteForm(RecordWithPlaceForm):
    """Údaje hrobu společné všem osobám, které u něj jsou."""

    class Meta:
        model = GraveSite
        fields = (
            "grave_site_type",
            "status",
            "place",
            "cemetery_name",
            "location_text",
            "section",
            "row",
            "grave_number",
            "inscription",
            "latitude",
            "longitude",
            "note",
            "access_level",
            "verification_status",
        )
        labels = {
            "grave_site_type": "Typ hrobového místa",
            "status": "Stav",
            "place": "Místo ze seznamu",
            "cemetery_name": "Název hřbitova",
            "location_text": "Lokalita",
            "section": "Oddíl",
            "row": "Řada",
            "grave_number": "Číslo hrobu",
            "inscription": "Přepis nápisu",
            "latitude": "Zeměpisná šířka",
            "longitude": "Zeměpisná délka",
            "note": "Poznámka k hrobu",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {
            "inscription": forms.Textarea(attrs={"rows": 3}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

    field_order = (
        "grave_site_type",
        "status",
        "place",
        "new_place_name",
        "new_place_type",
        "confirm_duplicate",
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["grave_site_type"].queryset = _active_or_current(
            GraveSiteType.objects, self.instance.grave_site_type_id
        )
        self.fields["grave_site_type"].empty_label = "Vyberte typ"


class NewGraveSiteForm(GraveSiteForm):
    """Nový hrob spolu s rolí osoby, pro kterou vzniká."""

    role = forms.ModelChoiceField(
        queryset=PersonGraveSiteRole.objects.filter(is_active=True),
        label="Role osoby",
        empty_label="Vyberte roli",
    )
    link_note = forms.CharField(
        label="Poznámka k vazbě osoby",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    field_order = ("role", *GraveSiteForm.field_order)


class GraveLinkForm(forms.ModelForm):
    """Vazba osoby na hrob; osobu i hrob určuje URL."""

    # Šablona formuláře záznamu vynechává pole uvedená v tomto atributu.
    hidden_field_names = ()

    class Meta:
        model = PersonGraveSite
        fields = ("role", "note", "access_level", "verification_status")
        labels = {
            "role": "Role osoby",
            "note": "Poznámka k vazbě osoby",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, actor, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = _active_or_current(
            PersonGraveSiteRole.objects, self.instance.role_id
        )
        self.fields["role"].empty_label = "Vyberte roli"
        self.fields["access_level"].choices = visible_access_choices(actor)

    def _post_clean(self) -> None:
        """Model validuje až služba, která zná osobu a hrob."""
