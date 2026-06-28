"""Views for the booking flow (Flow B)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import DetailView

from apps.caravans.models import Caravan

from .exceptions import BookingConflict
from .forms import BookingForm
from .models import Booking, PaymentMethod
from .services import create_booking


class BookingCreateView(LoginRequiredMixin, View):
    """`/book/<slug>/` — pick a date + slot, create a PENDING booking (Flow B).

    Creating the booking immediately locks its slots (§2.4). On conflict the
    form is re-rendered with suggested alternatives. After success the customer
    is sent to the payment step (added in Phase 5; for now to the summary page).
    """

    template_name = "bookings/booking_form.html"

    def get(self, request, slug):
        caravan = get_object_or_404(Caravan, slug=slug, is_active=True)
        form = BookingForm(
            initial={
                "customer_name": request.user.get_full_name() or request.user.get_username(),
                "customer_phone": getattr(request.user, "phone", ""),
            }
        )
        return render(request, self.template_name, {"caravan": caravan, "form": form})

    def post(self, request, slug):
        caravan = get_object_or_404(Caravan, slug=slug, is_active=True)
        form = BookingForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"caravan": caravan, "form": form})

        booking_type, period = form.booking_type_and_period
        try:
            booking = create_booking(
                user=request.user,
                caravan=caravan,
                date=form.cleaned_data["date"],
                booking_type=booking_type,
                period=period,
                customer_name=form.cleaned_data["customer_name"],
                customer_phone=form.cleaned_data["customer_phone"],
                payment_method=PaymentMethod.CASH,  # chosen at the payment step (Phase 5)
            )
        except BookingConflict as exc:
            return render(
                request,
                self.template_name,
                {
                    "caravan": caravan,
                    "form": form,
                    "conflict": str(exc),
                    "alternatives": exc.alternatives,
                },
            )

        messages.success(
            request,
            _("Your booking is held for you. Next, choose how you'd like to pay."),
        )
        return redirect("bookings:detail", pk=booking.pk)


class BookingDetailView(LoginRequiredMixin, DetailView):
    """`/book/<id>/summary/` — a customer's booking summary + status."""

    model = Booking
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"

    def get_queryset(self):
        qs = Booking.objects.select_related("caravan").prefetch_related("slots")
        if self.request.user.is_staff:
            return qs
        return qs.filter(user=self.request.user)
