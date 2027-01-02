from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest


class SystemValueAdminMixin(admin.ModelAdmin):
    """Chraň technickou identitu systémových číselníkových hodnot."""

    system_identity_fields = ("code",)

    def get_readonly_fields(
        self,
        request: HttpRequest,
        obj=None,
    ) -> tuple[str, ...]:
        readonly_fields = tuple(super().get_readonly_fields(request, obj))
        if obj is None or not getattr(obj, "is_system", False):
            return readonly_fields
        return tuple(
            dict.fromkeys(readonly_fields + self.system_identity_fields)
        )

    def has_delete_permission(
        self,
        request: HttpRequest,
        obj=None,
    ) -> bool:
        if obj is not None and getattr(obj, "is_system", False):
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change: bool) -> None:
        if change and obj.pk is not None:
            current = (
                obj.__class__._default_manager.select_for_update().get(
                    pk=obj.pk
                )
            )
            if current.is_system:
                obj.is_system = True
                for field_name in self.system_identity_fields:
                    setattr(obj, field_name, getattr(current, field_name))
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj) -> None:
        if getattr(obj, "is_system", False):
            raise PermissionDenied
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset) -> None:
        if queryset.filter(is_system=True).exists():
            raise PermissionDenied
        super().delete_queryset(request, queryset)


class CzechFieldFilter(admin.BooleanFieldListFilter):
    """Filtr Ano/Ne s českým názvem pole."""

    def __init__(
        self, field, request, params, model, model_admin, field_path
    ) -> None:
        super().__init__(
            field, request, params, model, model_admin, field_path
        )
        self.title = model_admin.field_labels.get(field_path, self.title)


class LookupAdmin(SystemValueAdminMixin):
    """Číselník s českými popisky.

    Popisky jsou jen zde, ne v modelu, aby kvůli nim nevznikala migrace.
    """

    field_labels = {
        "code": "Kód",
        "name": "Název",
        "description": "Popis",
        "sort_order": "Pořadí",
        "is_active": "Nabízet pro nové záznamy",
        "is_system": "Systémová hodnota",
    }
    # Věta o účelu číselníku nad formulářem i seznamem.
    lookup_note = ""
    list_display = (
        "lookup_code",
        "lookup_name",
        "lookup_order",
        "lookup_active",
        "lookup_system",
    )
    search_fields = ("code", "name")
    list_filter = (
        ("is_active", CzechFieldFilter),
        ("is_system", CzechFieldFilter),
    )

    @admin.display(description="Kód", ordering="code")
    def lookup_code(self, obj) -> str:
        return obj.code

    @admin.display(description="Název", ordering="name")
    def lookup_name(self, obj) -> str:
        return obj.name

    @admin.display(description="Pořadí", ordering="sort_order")
    def lookup_order(self, obj) -> int:
        return obj.sort_order

    @admin.display(
        description="Nabízet pro nové záznamy",
        ordering="is_active",
        boolean=True,
    )
    def lookup_active(self, obj) -> bool:
        return obj.is_active

    @admin.display(
        description="Systémová hodnota", ordering="is_system", boolean=True
    )
    def lookup_system(self, obj) -> bool:
        return obj.is_system

    def get_form(self, request, obj=None, change=False, **kwargs):
        # Platí pro upravitelná i pouze čtená pole.
        kwargs.setdefault("labels", self.field_labels)
        return super().get_form(request, obj, change=change, **kwargs)

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if not self.lookup_note:
            return fieldsets
        return [
            (name, options | {"description": self.lookup_note})
            for name, options in fieldsets
        ]

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(
            request,
            {"subtitle": self.lookup_note or None} | (extra_context or {}),
        )
