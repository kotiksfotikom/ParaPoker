from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, UserBan


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("ParaPoker", {"fields": ("balance", "is_moderator", "title", "frame", "name_color", "discord_id")}),
    )
    list_display = ("username", "email", "balance", "is_moderator", "is_staff")


admin.site.register(UserBan)
