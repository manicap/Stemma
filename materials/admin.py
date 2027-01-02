from django.contrib import admin

from common.admin import LookupAdmin

from .models import (
    AttachmentCategory,
    AttachmentRole,
    SourceRole,
    SourceType,
)


class AttachmentLookupAdmin(LookupAdmin):
    lookup_note = (
        "Tento číselník patří k přílohám (fotografie a soubory), "
        "ne ke zdrojům informací."
    )


admin.site.register(AttachmentCategory, AttachmentLookupAdmin)
admin.site.register(AttachmentRole, AttachmentLookupAdmin)
admin.site.register(SourceType, LookupAdmin)
admin.site.register(SourceRole, LookupAdmin)
