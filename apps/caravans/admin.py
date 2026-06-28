"""Admin for caravans."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Amenity, Caravan, CaravanImage


class CaravanImageInline(admin.TabularInline):
    model = CaravanImage
    extra = 1
    fields = ("image", "is_primary", "order")


@admin.register(Caravan)
class CaravanAdmin(admin.ModelAdmin):
    list_display = ("name_en", "name", "location", "is_active", "created_at")
    list_filter = ("is_active", "amenities")
    search_fields = ("name", "name_en", "location", "description", "description_en")
    prepopulated_fields = {"slug": ("name_en",)}
    filter_horizontal = ("amenities",)
    inlines = [CaravanImageInline]
    fieldsets = (
        (None, {"fields": ("name", "name_en", "slug", "is_active")}),
        (_("Details"), {"fields": ("description", "description_en", "amenities")}),
        (_("Location"), {"fields": ("location", "latitude", "longitude")}),
    )


@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    list_display = ("name_en", "name", "icon")
    search_fields = ("name", "name_en")
