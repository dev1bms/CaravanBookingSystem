"""Review models for Caravan Day."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class Review(models.Model):
    """A customer's review of a caravan, tied to one completed booking (§2.7).

    Exactly one review per booking (OneToOne). ``caravan`` is denormalised from
    the booking for cheap listing/aggregation. Reviews are hidden until an admin
    approves them (``is_approved``).
    """

    booking = models.OneToOneField(
        "bookings.Booking", on_delete=models.CASCADE, related_name="review"
    )
    caravan = models.ForeignKey(
        "caravans.Caravan", on_delete=models.CASCADE, related_name="reviews"
    )
    rating = models.PositiveSmallIntegerField(
        _("rating"),
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text=_("1 to 5 stars."),
    )
    comment = models.TextField(_("comment"), blank=True)
    is_approved = models.BooleanField(_("approved"), default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("review")
        verbose_name_plural = _("reviews")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.rating}★ for {self.caravan} (booking #{self.booking_id})"

    @property
    def author(self):
        """The customer who wrote the review (from the booking)."""
        return self.booking.user
