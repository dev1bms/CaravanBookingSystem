"""Views for the booking flow (Flow B)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import DetailView

from apps.caravans.models import Caravan
from apps.core.models import SiteSettings

from .exceptions import BookingConflict
from .forms import BookingForm, PaymentForm
from .models import Booking, BookingStatus, PaymentMethod
from .notifications import booking_request_link
from .payments import get_provider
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
        return redirect("bookings:payment", pk=booking.pk)


class _OwnedBookingMixin(LoginRequiredMixin):
    """Limit access to the booking's owner (staff see all)."""

    def get_queryset(self):
        qs = Booking.objects.select_related("caravan").prefetch_related("slots")
        if self.request.user.is_staff:
            return qs
        return qs.filter(user=self.request.user)


class PaymentView(_OwnedBookingMixin, View):
    """`/book/<id>/payment/` — choose a method, see bank details, confirm.

    The booking is already PENDING (slots locked). Confirming records the chosen
    method and surfaces the wa.me link on the summary page.
    """

    template_name = "bookings/payment.html"

    def _context(self, booking, form):
        return {
            "booking": booking,
            "form": form,
            "bank_details": SiteSettings.load().bank_details,
        }

    def get(self, request, pk):
        booking = get_object_or_404(self.get_queryset(), pk=pk)
        form = PaymentForm(initial={"payment_method": booking.payment_method})
        return render(request, self.template_name, self._context(booking, form))

    def post(self, request, pk):
        booking = get_object_or_404(self.get_queryset(), pk=pk)
        form = PaymentForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, self._context(booking, form))
        booking.payment_method = form.cleaned_data["payment_method"]
        booking.save(update_fields=["payment_method"])
        messages.success(
            request,
            _("Booking submitted! Send us your details on WhatsApp to speed up confirmation."),
        )
        return redirect("bookings:detail", pk=booking.pk)


class BookingDetailView(_OwnedBookingMixin, DetailView):
    """`/book/<id>/summary/` — a customer's booking summary + status."""

    model = Booking
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        site = SiteSettings.load()
        booking = self.object
        ctx["whatsapp_link"] = booking_request_link(booking, site)
        ctx["payment_provider"] = get_provider(booking.payment_method)
        ctx["is_pending"] = booking.status == BookingStatus.PENDING
        return ctx
