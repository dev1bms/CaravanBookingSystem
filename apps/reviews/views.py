"""Review submission view (build contract §2.7)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.bookings.models import Booking, BookingStatus

from .forms import ReviewForm


class ReviewCreateView(LoginRequiredMixin, View):
    """`/review/<booking_id>/` — review a caravan after the booking is COMPLETED.

    Only the booking's owner may review, only once, and only after checkout
    (status COMPLETED). New reviews are unapproved until an admin moderates them.
    """

    template_name = "reviews/review_form.html"

    def _get_booking(self, request, booking_id):
        return get_object_or_404(
            Booking.objects.select_related("caravan"),
            pk=booking_id,
            user=request.user,
        )

    def _redirect_if_ineligible(self, request, booking):
        if booking.status != BookingStatus.COMPLETED:
            messages.warning(request, _("You can review a caravan only after your booking is completed."))
            return redirect("bookings:detail", pk=booking.pk)
        if hasattr(booking, "review"):
            messages.info(request, _("You've already reviewed this booking."))
            return redirect("caravans:detail", slug=booking.caravan.slug)
        return None

    def get(self, request, booking_id):
        booking = self._get_booking(request, booking_id)
        if (redirect_response := self._redirect_if_ineligible(request, booking)):
            return redirect_response
        return render(request, self.template_name, {"booking": booking, "form": ReviewForm()})

    def post(self, request, booking_id):
        booking = self._get_booking(request, booking_id)
        if (redirect_response := self._redirect_if_ineligible(request, booking)):
            return redirect_response

        form = ReviewForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"booking": booking, "form": form})

        review = form.save(commit=False)
        review.booking = booking
        review.caravan = booking.caravan
        review.is_approved = False  # awaits moderation
        review.save()
        messages.success(request, _("Thanks for your review! It will appear once approved."))
        return redirect("caravans:detail", slug=booking.caravan.slug)
