"""Admin for core (SiteSettings singleton)."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import SiteSettings


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        (_("Pricing (OMR)"), {"fields": ("price_period", "price_full_day", "deposit_amount")}),
        (_("Booking policy"), {"fields": ("hold_minutes",)}),
        (
            _("Contact & social"),
            {
                "fields": (
                    "whatsapp_number",
                    "contact_phone",
                    "contact_email",
                    "instagram_url",
                    "tiktok_url",
                    "bank_details",
                )
            },
        ),
    )

    def has_add_permission(self, request):
        # Singleton: only allow creating the first row.
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
