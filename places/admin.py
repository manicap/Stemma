from django.contrib import admin

from common.admin import LookupAdmin

from .models import (
    GraveSiteType,
    PersonGraveSiteRole,
    PlaceType,
    ResidenceType,
)


admin.site.register(PlaceType, LookupAdmin)
admin.site.register(ResidenceType, LookupAdmin)
admin.site.register(GraveSiteType, LookupAdmin)
admin.site.register(PersonGraveSiteRole, LookupAdmin)
