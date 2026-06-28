"""Admin for reviews (moderation)."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Review


@admin.action(description=_("Approve selected reviews"))
def approve_reviews(modeladmin, request, queryset):
    updated = queryset.update(is_approved=True)
    modeladmin.message_user(request, _("Approved %(n)d review(s).") % {"n": updated})


@admin.action(description=_("Unapprove selected reviews"))
def unapprove_reviews(modeladmin, request, queryset):
    updated = queryset.update(is_approved=False)
    modeladmin.message_user(request, _("Unapproved %(n)d review(s).") % {"n": updated})


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("caravan", "rating", "is_approved", "author_display", "created_at")
    list_filter = ("is_approved", "rating", "caravan")
    search_fields = ("comment", "caravan__name", "caravan__name_en")
    readonly_fields = ("booking", "caravan", "created_at")
    actions = [approve_reviews, unapprove_reviews]

    @admin.display(description=_("Author"))
    def author_display(self, obj):
        return obj.author
