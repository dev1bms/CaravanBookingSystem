"""Admin for accounts."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (
        (_("Contact"), {"fields": ("phone", "whatsapp")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_("Contact"), {"fields": ("phone", "whatsapp")}),
    )
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "phone",
        "is_staff",
    )
    search_fields = ("username", "email", "first_name", "last_name", "phone")
