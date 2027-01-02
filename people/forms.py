from django import forms
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser
from django.db.models import Q

from common.choices import AccessLevel
from common.date_fields import PartialDateFormMixin
from common.permissions import can_view_access_level

from .models import (
    NameType,
    Person,
    PersonCategory,
    PersonName,
    Relationship,
    RelationshipType,
)


class PersonForm(forms.ModelForm):
    """RC formulář pro základní identifikační údaje osoby."""

    more_fields = ("category", "notes")

    class Meta:
        model = Person
        fields = (
            "first_name",
            "last_name",
            "gender",
            "category",
            "notes",
        )
        labels = {
            "first_name": "Jméno",
            "last_name": "Příjmení",
            "gender": "Pohlaví",
            "category": "Kategorie",
            "notes": "Poznámka",
        }
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 6}),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        category_id = self.instance.category_id
        category_filter = Q(is_active=True)
        if category_id is not None:
            category_filter |= Q(pk=category_id)
        self.fields["category"].queryset = PersonCategory.objects.filter(
            category_filter
        )
        self.fields["category"].empty_label = "Bez kategorie"

    def clean(self) -> dict[str, object]:
        cleaned_data = super().clean()
        if not (cleaned_data.get("first_name") or "").strip() and not (
            cleaned_data.get("last_name") or ""
        ).strip():
            message = "Vyplňte alespoň jméno nebo příjmení."
            self.add_error("first_name", message)
            self.add_error("last_name", message)
        return cleaned_data


class PersonCreateForm(forms.ModelForm):
    """Validate the approved person-creation fields for one current actor."""

    access_level = forms.ChoiceField(label="Přístup")
    field_order = ("first_name", "last_name", "gender")
    more_fields = (
        "title_before_name",
        "title_after_name",
        "category",
        "notes",
        "access_level",
    )

    class Meta:
        model = Person
        fields = (
            "title_before_name",
            "first_name",
            "last_name",
            "title_after_name",
            "gender",
            "category",
            "notes",
            "access_level",
        )
        labels = {
            "title_before_name": "Titul před jménem",
            "first_name": "Jméno",
            "last_name": "Příjmení",
            "title_after_name": "Titul za jménem",
            "gender": "Pohlaví",
            "category": "Kategorie",
            "notes": "Poznámka",
        }
        widgets = {"notes": forms.Textarea(attrs={"rows": 6})}

    def __init__(
        self,
        *args,
        actor: AbstractBaseUser | AnonymousUser,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = PersonCategory.objects.filter(
            is_active=True
        )
        self.fields["category"].empty_label = "Bez kategorie"
        self.fields["access_level"].choices = tuple(
            (value, label)
            for value, label in AccessLevel.choices
            if can_view_access_level(actor=actor, access_level=value)
        )
        self.fields["access_level"].initial = AccessLevel.PUBLIC

    def clean(self) -> dict[str, object]:
        cleaned_data = super().clean()
        if not (cleaned_data.get("first_name") or "").strip() and not (
            cleaned_data.get("last_name") or ""
        ).strip():
            message = "Vyplňte alespoň jméno nebo příjmení."
            self.add_error("first_name", message)
            self.add_error("last_name", message)
        return cleaned_data


_RELATIONSHIP_COUNTERPART_LABELS = {
    "parent": "Rodič",
    "child": "Dítě",
    "partner": "Partner nebo partnerka",
    "guardian": "Druhá osoba",
    "sibling": "Sourozenec",
    "friend": "Rodinný přítel nebo přítelkyně",
    "other": "Související osoba",
}
_RELATIONSHIP_TYPE_LABELS = {
    "biological_parent": "Biologický",
    "adoptive_parent": "Adoptivní",
    "step_parent": "Nevlastní",
    "foster_parent": "Pěstounský",
    "sibling": "Biologický (rodiče nejsou známí)",
    "adoptive_sibling": "Adoptivní",
    "step_sibling": "Nevlastní",
    "social_sibling": "Sociální (blízký jako sourozenec)",
}


class PersonRelationshipForm(PartialDateFormMixin, forms.ModelForm):
    """HTTP validace zápisu a úpravy vazby osoby.

    Účastníky ani libovolný typ formulář nepřijímá: typ lze volit jen mezi
    ``type_codes`` a protistranu jen při vytvoření z osob předaných
    autorizovaným person browserem.
    """

    # Prázdná hodnota = výchozí (nový vztah) nebo beze změny (úprava).
    relationship_type_code = forms.ChoiceField(label="Typ", required=False)
    direction = forms.ChoiceField(
        label="Směr poručenství",
        choices=(
            ("", "Vyberte směr"),
            ("ward", "Tato osoba je poručník"),
            ("guardian", "Tato osoba je svěřenec"),
        ),
    )

    counterpart = forms.ModelChoiceField(
        queryset=Person.objects.none(),
        label="Osoba",
        empty_label="Vyberte osobu",
    )

    field_order = (
        "direction",
        "relationship_type_code",
        "counterpart",
        "date_text",
    )
    more_fields = (
        "original_date_text",
        "date_note",
        "note",
        "access_level",
        "verification_status",
    )

    class Meta:
        model = Relationship
        fields = (
            "original_date_text",
            "date_note",
            "note",
            "access_level",
            "verification_status",
        )
        labels = {
            "original_date_text": "Původní zápis v prameni",
            "date_note": "Poznámka k datu",
            "note": "Poznámka",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {
            "date_note": forms.Textarea(attrs={"rows": 3}),
            "note": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(
        self,
        *args,
        actor: AbstractBaseUser | AnonymousUser,
        kind: str | None = None,
        counterpart_ids: tuple[int, ...] = (),
        counterpart_labels: dict[int, str] | None = None,
        types: tuple[RelationshipType, ...] = (),
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        types_by_code = {item.code: item for item in types}
        if len(types_by_code) > 1:
            field = self.fields["relationship_type_code"]
            field.choices = tuple(
                (code, label)
                for code, label in _RELATIONSHIP_TYPE_LABELS.items()
                if code in types_by_code
            )
            field.initial = self.instance.relationship_type.code
            selected = self.data.get("relationship_type_code")
            if selected in types_by_code:
                # model validuje rozmezí proti právě zvolenému typu
                self.instance.relationship_type = types_by_code[selected]
        else:
            del self.fields["relationship_type_code"]
        if self.instance.relationship_type.code == "other":
            self.fields["note"].required = True
            self.fields["note"].label = "Co vazba znamená (poznámka)"
        if kind != "guardian":
            del self.fields["direction"]
        # O období rozhoduje právě zvolený typ; popisek platí pro celou skupinu.
        self.date_field.configure(
            supports_range=self.instance.relationship_type.supports_date_range,
            subject="Tento typ vztahu",
            type_field="relationship_type_code"
            if "relationship_type_code" in self.fields
            else "",
            range_types=tuple(
                code
                for code, item in types_by_code.items()
                if item.supports_date_range
            ),
        )
        if kind is None:
            del self.fields["counterpart"]
        else:
            self.fields["counterpart"].label = (
                _RELATIONSHIP_COUNTERPART_LABELS[kind]
            )
            self.fields["counterpart"].queryset = Person.objects.filter(
                pk__in=counterpart_ids,
            ).order_by("last_name", "first_name", "pk")
            if counterpart_labels:
                self.fields["counterpart"].label_from_instance = (
                    lambda person: counterpart_labels.get(
                        person.pk, str(person)
                    )
                )
            self.fields["counterpart"].widget.attrs[
                "data-relationship-person-select"
            ] = ""
        self.fields["access_level"].choices = tuple(
            (value, label)
            for value, label in AccessLevel.choices
            if can_view_access_level(actor=actor, access_level=value)
        )


class PersonNameForm(PartialDateFormMixin, forms.ModelForm):
    """HTTP validace alternativního jména; normalizace se nepřijímá."""

    field_order = ("name_type", "value", "date_text")
    more_fields = (
        "original_date_text",
        "date_note",
        "note",
        "access_level",
        "verification_status",
    )

    class Meta:
        model = PersonName
        fields = (
            "name_type",
            "value",
            "note",
            "original_date_text",
            "date_note",
            "access_level",
            "verification_status",
        )
        labels = {
            "name_type": "Typ jména",
            "value": "Jméno",
            "note": "Poznámka",
            "original_date_text": "Původní zápis v prameni",
            "date_note": "Poznámka k datu",
            "access_level": "Přístup",
            "verification_status": "Ověření",
        }
        widgets = {
            "note": forms.Textarea(attrs={"rows": 3}),
            "date_note": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, actor, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        current = self.instance.name_type_id
        self.fields["name_type"].queryset = NameType.objects.filter(
            Q(is_active=True) | Q(pk=current)
        ).order_by("sort_order", "name")
        self.fields["name_type"].empty_label = "Vyberte typ"
        self.fields["access_level"].choices = tuple(
            (value, label)
            for value, label in AccessLevel.choices
            if can_view_access_level(actor=actor, access_level=value)
        )


class PersonNameArchiveForm(forms.Form):
    """Volitelný důvod archivace jména."""

    reason = forms.CharField(
        label="Důvod archivace",
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
