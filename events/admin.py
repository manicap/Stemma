from django.contrib import admin

from common.admin import LookupAdmin

from .models import (
    AllowedEventRole,
    EventType,
    ParticipantRole,
)


@admin.register(EventType)
class EventTypeAdmin(LookupAdmin):
    field_labels = LookupAdmin.field_labels | {
        "supports_date_range": "Může trvat období",
        "allows_place": "Může mít místo",
        "default_show_in_overview": "Výchozí zobrazení v přehledu",
        "default_access_level": "Výchozí přístup",
    }


admin.site.register(ParticipantRole, LookupAdmin)


@admin.register(AllowedEventRole)
class AllowedEventRoleAdmin(LookupAdmin):
    system_identity_fields = ("event_type", "participant_role")
    field_labels = LookupAdmin.field_labels | {
        "event_type": "Typ události",
        "participant_role": "Role účastníka",
        "min_count": "Nejméně účastníků",
        "max_count": "Nejvíce účastníků",
    }
    list_display = ("__str__", "lookup_order", "lookup_active", "lookup_system")
    search_fields = ("event_type__name", "participant_role__name")
