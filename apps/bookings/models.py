"""Booking models for Caravan Day.

The no-double-booking guarantee (build contract §2.3) is implemented across
three layers:

* **Layer 1 — atomic model:** :class:`BookedSlot`, one row per
  (caravan, date, period), with an ``is_active`` flag.
* **Layer 2 — DB constraint:** a partial unique constraint on
  ``(caravan, date, period)`` where ``is_active=True`` (see ``Meta`` below).
  This is the only thing that actually prevents a double booking under
  concurrency and must never be replaced by a Python-only check.
* **Layer 3 — transactional creation:** handled in
  :mod:`apps.bookings.services` (Phase 3).
"""

from django.conf import settings
from django.db import models, transaction
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from .exceptions import InvalidTransition


class Period(models.TextChoices):
    """The three fixed daily time slots (§2.1)."""

    P1 = "P1", _("Morning (07:00–11:00)")
    P2 = "P2", _("Day (12:00–20:00)")
    P3 = "P3", _("Night (from 21:00)")


#: The periods that make up a full-day booking.
FULL_DAY_PERIODS = [Period.P1, Period.P2, Period.P3]


class BookingType(models.TextChoices):
    PERIOD = "PERIOD", _("Single period")
    FULL_DAY = "FULL_DAY", _("Full day")


class BookingStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    CONFIRMED = "CONFIRMED", _("Confirmed")
    REJECTED = "REJECTED", _("Rejected")
    CANCELLED = "CANCELLED", _("Cancelled")
    COMPLETED = "COMPLETED", _("Completed")


class DepositStatus(models.TextChoices):
    HELD = "HELD", _("Held")
    REFUNDED = "REFUNDED", _("Refunded")
    FORFEITED = "FORFEITED", _("Forfeited")


class PaymentMethod(models.TextChoices):
    CASH = "CASH", _("Cash")
    BANK_TRANSFER = "BANK_TRANSFER", _("Bank transfer")
    # Reserved for a future payment gateway (Apple Pay / Thawani / Stripe).
    APPLE_PAY = "APPLE_PAY", _("Apple Pay")


#: Statuses whose slots occupy the calendar (§2.5).
ACTIVE_SLOT_STATUSES = {BookingStatus.PENDING, BookingStatus.CONFIRMED}


class Booking(models.Model):
    """A customer's booking of a caravan for a date (one or all periods).

    A booking is decomposed into atomic :class:`BookedSlot` rows: one for a
    single period, three for a full day. Status transitions are restricted to
    the allowed set in §2.5 via :meth:`confirm`, :meth:`reject`, :meth:`cancel`
    and :meth:`complete`.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    caravan = models.ForeignKey(
        "caravans.Caravan", on_delete=models.PROTECT, related_name="bookings"
    )
    date = models.DateField(_("date"))
    booking_type = models.CharField(
        _("booking type"),
        max_length=10,
        choices=BookingType.choices,
        default=BookingType.PERIOD,
    )
    status = models.CharField(
        _("status"),
        max_length=10,
        choices=BookingStatus.choices,
        default=BookingStatus.PENDING,
    )
    deposit_status = models.CharField(
        _("deposit status"),
        max_length=10,
        choices=DepositStatus.choices,
        default=DepositStatus.HELD,
    )
    total_price = models.DecimalField(
        _("total price (OMR)"), max_digits=8, decimal_places=3
    )
    deposit_amount = models.DecimalField(
        _("deposit (OMR)"), max_digits=8, decimal_places=3
    )
    customer_name = models.CharField(_("customer name"), max_length=120, blank=True)
    customer_phone = models.CharField(_("customer phone"), max_length=20, blank=True)
    payment_method = models.CharField(
        _("payment method"),
        max_length=15,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    hold_expires_at = models.DateTimeField(_("hold expires at"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("booking")
        verbose_name_plural = _("bookings")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["caravan", "date"]),
            models.Index(fields=["status"]),
            models.Index(fields=["hold_expires_at"]),
        ]

    def __str__(self) -> str:
        return f"Booking #{self.pk} — {self.caravan} on {self.date}"

    # -- helpers ---------------------------------------------------------- #
    @property
    def is_full_day(self) -> bool:
        return self.booking_type == BookingType.FULL_DAY

    @property
    def periods(self) -> list[str]:
        """All period codes for this booking (historical, ordered)."""
        return list(self.slots.order_by("period").values_list("period", flat=True))

    @property
    def active_periods(self) -> list[str]:
        """Period codes whose slots are currently active."""
        return list(
            self.slots.filter(is_active=True)
            .order_by("period")
            .values_list("period", flat=True)
        )

    @property
    def period_labels(self) -> list[str]:
        """Human-readable labels for this booking's periods."""
        return [str(Period(code).label) for code in self.periods]

    # -- lifecycle (§2.5) ------------------------------------------------- #
    def _require_status(self, *allowed: str) -> None:
        if self.status not in allowed:
            raise InvalidTransition(
                f"Cannot transition booking #{self.pk} from '{self.status}'; "
                f"expected one of: {', '.join(allowed)}."
            )

    def _deactivate_slots(self) -> None:
        """Free this booking's slots (set ``is_active=False``)."""
        self.slots.update(is_active=False)

    def confirm(self) -> "Booking":
        """PENDING → CONFIRMED (admin). Slots stay active; hold is cleared."""
        self._require_status(BookingStatus.PENDING)
        with transaction.atomic():
            self.status = BookingStatus.CONFIRMED
            self.hold_expires_at = None
            self.save(update_fields=["status", "hold_expires_at"])
        return self

    def reject(self) -> "Booking":
        """PENDING → REJECTED (admin). Frees the slots."""
        self._require_status(BookingStatus.PENDING)
        with transaction.atomic():
            self.status = BookingStatus.REJECTED
            self.hold_expires_at = None
            self.save(update_fields=["status", "hold_expires_at"])
            self._deactivate_slots()
        return self

    def cancel(self) -> "Booking":
        """PENDING|CONFIRMED → CANCELLED. Frees the slots."""
        self._require_status(BookingStatus.PENDING, BookingStatus.CONFIRMED)
        with transaction.atomic():
            self.status = BookingStatus.CANCELLED
            self.hold_expires_at = None
            self.save(update_fields=["status", "hold_expires_at"])
            self._deactivate_slots()
        return self

    def complete(self) -> "Booking":
        """CONFIRMED → COMPLETED (after checkout). Frees the now-past slots."""
        self._require_status(BookingStatus.CONFIRMED)
        with transaction.atomic():
            self.status = BookingStatus.COMPLETED
            self.save(update_fields=["status"])
            self._deactivate_slots()
        return self

    # -- deposit lifecycle (§2.6) ---------------------------------------- #
    def _require_completed_for_deposit(self) -> None:
        if self.status != BookingStatus.COMPLETED:
            raise InvalidTransition(
                f"Deposit can only be settled after the booking is COMPLETED "
                f"(booking #{self.pk} is '{self.status}')."
            )

    def refund_deposit(self) -> "Booking":
        """HELD → REFUNDED (clean, after COMPLETED)."""
        self._require_completed_for_deposit()
        self.deposit_status = DepositStatus.REFUNDED
        self.save(update_fields=["deposit_status"])
        return self

    def forfeit_deposit(self) -> "Booking":
        """HELD → FORFEITED (damage, after COMPLETED)."""
        self._require_completed_for_deposit()
        self.deposit_status = DepositStatus.FORFEITED
        self.save(update_fields=["deposit_status"])
        return self


class BookedSlot(models.Model):
    """One atomic (caravan, date, period) reservation row.

    The partial unique constraint below is the heart of the no-double-booking
    guarantee: at most one *active* row may exist per (caravan, date, period).
    Inactive rows (cancelled / rejected / completed / expired) are ignored by
    the constraint, which frees the slot while preserving history.
    """

    booking = models.ForeignKey(
        Booking, on_delete=models.CASCADE, related_name="slots"
    )
    caravan = models.ForeignKey(
        "caravans.Caravan", on_delete=models.PROTECT, related_name="booked_slots"
    )
    date = models.DateField(_("date"))
    period = models.CharField(_("period"), max_length=2, choices=Period.choices)
    is_active = models.BooleanField(_("active"), default=True)

    class Meta:
        verbose_name = _("booked slot")
        verbose_name_plural = _("booked slots")
        constraints = [
            models.UniqueConstraint(
                fields=["caravan", "date", "period"],
                condition=Q(is_active=True),
                name="uniq_active_slot_per_caravan_date_period",
            )
        ]
        indexes = [
            models.Index(
                fields=["caravan", "date", "is_active"],
                name="idx_slot_caravan_date_active",
            )
        ]

    def __str__(self) -> str:
        state = "active" if self.is_active else "inactive"
        return f"{self.caravan} {self.date} {self.period} ({state})"
