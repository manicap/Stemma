from django.contrib import admin

from common.admin import LookupAdmin

from .models import HealthRecordType


admin.site.register(HealthRecordType, LookupAdmin)
