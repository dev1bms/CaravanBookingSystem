"""Custom staff dashboard (build contract Phase 8).

A staff-only operational console: bookings lifecycle (confirm/reject/cancel/
complete), deposit settlement (refund/forfeit), caravan CRUD shortcuts, price &
settings management, customers list, and review moderation. Django Admin remains
available; this is the day-to-day tool.
"""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import ListView, TemplateView, UpdateView

from apps.bookings.exceptions import InvalidTransition
from apps.bookings.models import Booking, BookingStatus
from apps.bookings.notifications import get_notifier
from apps.caravans.models import Caravan
from apps.reviews.models import Review

from .forms import SiteSettingsForm
from .models import SiteSettings

User = get_user_model()


NAV_ITEMS = [
    ("home", _("Overview")),
    ("bookings", _("Bookings")),
    ("caravans", _("Caravans")),
    ("customers", _("Customers")),
    ("reviews", _("Reviews")),
    ("settings", _("Settings")),
]


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Allow only authenticated staff users; injects dashboard nav."""

    def test_func(self):
        return self.request.user.is_staff

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["nav_items"] = NAV_ITEMS
        return ctx


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
class DashboardHome(StaffRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        bookings = Booking.objects.all()
        ctx["stats"] = {
            "pending": bookings.filter(status=BookingStatus.PENDING).count(),
            "confirmed": bookings.filter(status=BookingStatus.CONFIRMED).count(),
            "completed": bookings.filter(status=BookingStatus.COMPLETED).count(),
            "today": bookings.filter(date=timezone.localdate()).count(),
            "caravans": Caravan.objects.count(),
            "pending_reviews": Review.objects.filter(is_approved=False).count(),
        }
        ctx["recent"] = bookings.select_related("caravan", "user").order_by("-created_at")[:10]
        return ctx


# --------------------------------------------------------------------------- #
# Bookings
# --------------------------------------------------------------------------- #
class DashboardBookings(StaffRequiredMixin, ListView):
    template_name = "dashboard/bookings.html"
    context_object_name = "bookings"
    paginate_by = 25

    def get_queryset(self):
        qs = Booking.objects.select_related("caravan", "user").order_by("-created_at")
        status = self.request.GET.get("status")
        if status in BookingStatus.values:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = BookingStatus.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


def _notify_customer(request, booking, method_name):
    """Surface a one-click wa.me link to the customer after a status change."""
    note = getattr(get_notifier(), method_name)(booking)
    if note.link:
        messages.info(
            request,
            format_html(
                '<a href="{}" target="_blank" rel="noopener" class="underline font-bold">'
                "Notify {} on WhatsApp</a>",
                note.link,
                booking.customer_phone,
            ),
        )


class BookingAction(StaffRequiredMixin, View):
    """POST-only booking lifecycle + deposit actions."""

    def post(self, request, pk, action):
        booking = get_object_or_404(Booking, pk=pk)
        try:
            if action == "confirm":
                booking.confirm()
                _notify_customer(request, booking, "booking_confirmed")
            elif action == "reject":
                booking.reject()
                _notify_customer(request, booking, "booking_rejected")
            elif action == "cancel":
                booking.cancel()
            elif action == "complete":
                booking.complete()
            elif action == "refund":
                booking.refund_deposit()
            elif action == "forfeit":
                booking.forfeit_deposit()
            else:
                messages.error(request, _("Unknown action."))
                return self._back(request)
            messages.success(request, _("Booking #%(pk)s updated.") % {"pk": booking.pk})
        except InvalidTransition as exc:
            messages.error(request, str(exc))
        return self._back(request)

    def _back(self, request):
        return redirect(request.META.get("HTTP_REFERER") or reverse("dashboard:bookings"))


# --------------------------------------------------------------------------- #
# Caravans (CRUD shortcuts to Django admin)
# --------------------------------------------------------------------------- #
class DashboardCaravans(StaffRequiredMixin, ListView):
    template_name = "dashboard/caravans.html"
    context_object_name = "caravans"

    def get_queryset(self):
        return Caravan.objects.annotate(booking_count=Count("bookings")).order_by("name_en")


class CaravanToggle(StaffRequiredMixin, View):
    def post(self, request, pk):
        caravan = get_object_or_404(Caravan, pk=pk)
        caravan.is_active = not caravan.is_active
        caravan.save(update_fields=["is_active"])
        messages.success(
            request,
            _("%(name)s is now %(state)s.")
            % {"name": caravan.name_en, "state": _("active") if caravan.is_active else _("hidden")},
        )
        return redirect("dashboard:caravans")


# --------------------------------------------------------------------------- #
# Customers
# --------------------------------------------------------------------------- #
class DashboardCustomers(StaffRequiredMixin, ListView):
    template_name = "dashboard/customers.html"
    context_object_name = "customers"
    paginate_by = 50

    def get_queryset(self):
        return (
            User.objects.filter(is_staff=False)
            .annotate(booking_count=Count("bookings"))
            .order_by("-date_joined")
        )


# --------------------------------------------------------------------------- #
# Reviews moderation
# --------------------------------------------------------------------------- #
class DashboardReviews(StaffRequiredMixin, ListView):
    template_name = "dashboard/reviews.html"
    context_object_name = "reviews"
    paginate_by = 25

    def get_queryset(self):
        return Review.objects.select_related("caravan", "booking__user").order_by(
            "is_approved", "-created_at"
        )


class ReviewAction(StaffRequiredMixin, View):
    def post(self, request, pk, action):
        review = get_object_or_404(Review, pk=pk)
        if action == "approve":
            review.is_approved = True
        elif action == "unapprove":
            review.is_approved = False
        else:
            messages.error(request, _("Unknown action."))
            return redirect("dashboard:reviews")
        review.save(update_fields=["is_approved"])
        messages.success(request, _("Review updated."))
        return redirect("dashboard:reviews")


# --------------------------------------------------------------------------- #
# Settings / pricing
# --------------------------------------------------------------------------- #
class DashboardSettings(StaffRequiredMixin, UpdateView):
    form_class = SiteSettingsForm
    template_name = "dashboard/settings.html"
    success_url = reverse_lazy("dashboard:settings")

    def get_object(self, queryset=None):
        return SiteSettings.load()

    def form_valid(self, form):
        messages.success(self.request, _("Settings saved."))
        return super().form_valid(form)
