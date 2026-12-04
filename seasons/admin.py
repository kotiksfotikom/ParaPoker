from django.contrib import admin

from .models import AuditLog, Season

admin.site.register(Season)
admin.site.register(AuditLog)
