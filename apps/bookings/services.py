"""Booking domain services (build contract §6).

All booking business logic lives here — views call these functions and templates
render the results. Money math uses :class:`~decimal.Decimal` sourced from
:class:`~apps.core.models.SiteSettings`.

The no-double-booking guarantee (§2.3) is enforced by :func:`create_booking`:
slots are written with ``bulk_create`` inside a single ``transaction.atomic()``
block, so if *any* requested period collides with the partial unique constraint
the whole transaction rolls back — no partial booking, no orphan rows. The
``IntegrityError`` is translated into a friendly :class:`BookingConflict`.
"""

from datetime import date as date_cls
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.caravans.models import Caravan
from apps.core.models import SiteSettings

from .exceptions import BookingConflict
from .models import (
    FULL_DAY_PERIODS,
    BookedSlot,
    Booking,
    BookingStatus,
    BookingType,
    Period,
)

# --------------------------------------------------------------------------- #
# Availability queries (§6.2)
# --------------------------------------------------------------------------- #
def taken_periods(caravan: Caravan, date: date_cls) -> set[str]:
    """Period codes already locked (active slots) for a caravan on a date."""
    return set(
        BookedSlot.objects.filter(
            caravan=caravan, date=date, is_active=True
        ).values_list("period", flat=True)
    )


def available_periods(caravan: Caravan, date: date_cls) -> list[str]:
    """Period codes still free for a caravan on a date (Flow B)."""
    taken = taken_periods(caravan, date)
    return [p for p in Period.values if p not in taken]


def available_caravans(date: date_cls, period: str):
    """Active caravans free for ``period`` on ``date`` (Flow A).

    ``period`` may be a single period code (``"P1"``/``"P2"``/``"P3"``) or
    ``"FULL_DAY"``, in which case only caravans with *no* active slot that day
    qualify.
    """
    busy = BookedSlot.objects.filter(date=date, is_active=True)
    if period == BookingType.FULL_DAY:
        busy_ids = busy.values_list("caravan_id", flat=True)
    else:
        busy_ids = busy.filter(period=period).values_list("caravan_id", flat=True)
    return Caravan.objects.filter(is_active=True).exclude(id__in=busy_ids)


def suggest_alternatives(caravan: Caravan, date: date_cls, periods: list[str]) -> dict:
    """Alternatives to offer on conflict: other free periods + other caravans."""
    pivot = periods[0] if len(periods) == 1 else BookingType.FULL_DAY
    return {
        "other_periods": available_periods(caravan, date),
        "other_caravans": available_caravans(date, pivot),
    }


# --------------------------------------------------------------------------- #
# Booking creation (§6.1) — atomic, conflict-safe
# --------------------------------------------------------------------------- #
def _periods_for(booking_type: str, period: str | None) -> list[str]:
    if booking_type == BookingType.FULL_DAY:
        return list(FULL_DAY_PERIODS)
    if period not in Period.values:
        raise ValueError("A valid period (P1/P2/P3) is required for a single-period booking.")
    return [period]


def create_booking(
    *,
    user,
    caravan: Caravan,
    date: date_cls,
    booking_type: str,
    customer_name: str,
    customer_phone: str,
    payment_method: str,
    period: str | None = None,
) -> Booking:
    """Create a PENDING booking and its slot rows atomically.

    Raises :class:`BookingConflict` (carrying suggested alternatives) if any
    requested slot is already taken. Raises :class:`ValueError` for invalid
    input.
    """
    periods = _periods_for(booking_type, period)

    site = SiteSettings.load()
    total_price = site.price_full_day if booking_type == BookingType.FULL_DAY else site.price_period
    deposit = site.deposit_amount
    hold_expires_at = timezone.now() + timedelta(minutes=site.hold_minutes)

    try:
        with transaction.atomic():
            booking = Booking.objects.create(
                user=user,
                caravan=caravan,
                date=date,
                booking_type=booking_type,
                status=BookingStatus.PENDING,
                total_price=total_price,
                deposit_amount=deposit,
                customer_name=customer_name,
                customer_phone=customer_phone,
                payment_method=payment_method,
                hold_expires_at=hold_expires_at,
            )
            BookedSlot.objects.bulk_create(
                [
                    BookedSlot(
                        booking=booking,
                        caravan=caravan,
                        date=date,
                        period=p,
                        is_active=True,
                    )
                    for p in periods
                ]
            )
    except IntegrityError:
        # One or more periods collided with the partial unique constraint; the
        # whole transaction rolled back. Offer alternatives.
        raise BookingConflict(
            _("Sorry — one or more of those time slots were just booked. Please pick another."),
            alternatives=suggest_alternatives(caravan, date, periods),
        )
    return booking


# --------------------------------------------------------------------------- #
# Lifecycle (§6.3) — thin wrappers over the model transitions.
# Notification hooks are added in Phase 6.
# --------------------------------------------------------------------------- #
def confirm(booking: Booking) -> Booking:
    return booking.confirm()


def reject(booking: Booking) -> Booking:
    return booking.reject()


def cancel(booking: Booking) -> Booking:
    return booking.cancel()


def complete(booking: Booking) -> Booking:
    return booking.complete()


# --------------------------------------------------------------------------- #
# Hold policy (§2.4)
# --------------------------------------------------------------------------- #
def release_expired_holds(now=None) -> int:
    """Release PENDING bookings whose hold has expired (frees their slots).

    Returns the number of bookings released. Driven by the
    ``release_expired_holds`` management command (cron-able).
    """
    now = now or timezone.now()
    expired = Booking.objects.filter(
        status=BookingStatus.PENDING, hold_expires_at__lt=now
    )
    released = 0
    for booking in expired:
        booking.cancel()  # PENDING -> CANCELLED, slots set inactive
        released += 1
    return released
