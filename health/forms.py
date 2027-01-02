from django import forms

from common.choices import AccessLevel
from common.date_fields import PartialDateFormMixin

from .models import HealthRecord, HealthRecordType
from .permissions import can_view_health_record_access


class HealthRecordArchiveForm(forms.Form):
    """Transportní formulář volitelného důvodu archivace."""

    reason = forms.CharField(
        label="Důvod archivace",
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class HealthRecordRestoreForm(forms.Form):
    """Prázdný potvrzovací formulář obnovy archivovaného záznamu."""


class HealthRecordSoftDeleteForm(forms.Form):
    """Transportní formulář povinného důvodu odstranění."""

    deletion_reason = forms.CharField(
        label="Důvod odstranění",
        required=True,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class HealthRecordForm(PartialDateFormMixin, forms.ModelForm):
    """HTTP validation for the user-editable HealthRecord snapshot."""

    class Meta:
        model = HealthRecord
        fields = (
            "record_type",
            "title",
            "description",
            "provider_name",
            "note",
            "access_level",
            "verification_status",
            "original_date_text",
            "date_note",
        )
        labels = {
            "record_type": "Typ záznamu",
            "title": "Název",
            "description": "Popis",
            "provider_name": "Poskytovatel",
            "note": "Poznámka",
            "access_level": "Přístup",
            "verification_status": "Ověření",
            "original_date_text": "Původní zápis v prameni",
            "date_note": "Poznámka k datu",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "note": forms.Textarea(attrs={"rows": 4}),
            "date_note": forms.Textarea(attrs={"rows": 3}),
        }

    field_order = ("record_type", "title", "date_text")
    more_fields = (
        "original_date_text",
        "date_note",
        "note",
        "access_level",
        "verification_status",
    )

    def __init__(self, *args, actor, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["record_type"].queryset = HealthRecordType.objects.filter(
            is_active=True
        )
        self.fields["access_level"].choices = tuple(
            (value, label)
            for value, label in AccessLevel.choices
            if value in (AccessLevel.RESTRICTED, AccessLevel.ADMIN_ONLY)
            and can_view_health_record_access(
                actor=actor,
                access_level=value,
            )
        )
