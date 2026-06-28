"""Admin for bookings, including lifecycle actions (§2.5)."""

from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .exceptions import InvalidTransition
from .models import BookedSlot, Booking
from .notifications import get_notifier


class BookedSlotInline(admin.TabularInline):
    model = BookedSlot
    extra = 0
    fields = ("caravan", "date", "period", "is_active")
    readonly_fields = ("caravan", "date", "period")


def _apply_transition(modeladmin, request, queryset, method_name, verb, notify=None):
    done, skipped = 0, 0
    notifier = get_notifier()
    for booking in queryset:
        try:
            getattr(booking, method_name)()
        except InvalidTransition as exc:
            skipped += 1
            modeladmin.message_user(request, str(exc), level=messages.WARNING)
            continue
        done += 1
        # On confirm/reject, surface a one-click WhatsApp link to the customer.
        if notify:
            note = getattr(notifier, notify)(booking)
            if note.link:
                modeladmin.message_user(
                    request,
                    format_html(
                        'Booking #{} — <a href="{}" target="_blank" rel="noopener">'
                        "notify {} on WhatsApp</a>",
                        booking.pk,
                        note.link,
                        booking.customer_phone,
                    ),
                    level=messages.INFO,
                )
    if done:
        modeladmin.message_user(request, _("%(verb)s %(n)d booking(s).") % {"verb": verb, "n": done})
    if skipped and not done:
        modeladmin.message_user(request, _("No bookings changed."), level=messages.WARNING)


@admin.action(description=_("Confirm selected bookings"))
def confirm_bookings(modeladmin, request, queryset):
    _apply_transition(modeladmin, request, queryset, "confirm", _("Confirmed"), notify="booking_confirmed")


@admin.action(description=_("Reject selected bookings"))
def reject_bookings(modeladmin, request, queryset):
    _apply_transition(modeladmin, request, queryset, "reject", _("Rejected"), notify="booking_rejected")


@admin.action(description=_("Cancel selected bookings"))
def cancel_bookings(modeladmin, request, queryset):
    _apply_transition(modeladmin, request, queryset, "cancel", _("Cancelled"))


@admin.action(description=_("Mark selected bookings completed"))
def complete_bookings(modeladmin, request, queryset):
    _apply_transition(modeladmin, request, queryset, "complete", _("Completed"))


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "caravan",
        "date",
        "booking_type",
        "status",
        "deposit_status",
        "total_price",
        "customer_name",
        "created_at",
    )
    list_filter = ("status", "deposit_status", "booking_type", "payment_method", "date")
    search_fields = (
        "customer_name",
        "customer_phone",
        "user__username",
        "caravan__name",
        "caravan__name_en",
    )
    date_hierarchy = "date"
    autocomplete_fields = ("caravan",)
    readonly_fields = ("created_at",)
    inlines = [BookedSlotInline]
    actions = [confirm_bookings, reject_bookings, cancel_bookings, complete_bookings]


@admin.register(BookedSlot)
class BookedSlotAdmin(admin.ModelAdmin):
    list_display = ("caravan", "date", "period", "is_active", "booking")
    list_filter = ("is_active", "period", "date")
    search_fields = ("caravan__name", "caravan__name_en")
