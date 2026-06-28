"""Phase 1 — prove the partial unique constraint on BookedSlot (§2.3, Layer 2).

The fuller booking-engine behaviour (single vs full day, alternatives,
concurrency, hold expiry) is tested in Phase 3.
"""

import pytest
from django.db import IntegrityError, transaction

from apps.bookings.models import BookedSlot, Period

from .conftest import BOOKING_DATE, make_booking

pytestmark = pytest.mark.django_db


def test_duplicate_active_slot_is_rejected(user, caravan):
    """Two active rows for the same (caravan, date, period) must not coexist."""
    booking = make_booking(user, caravan)
    BookedSlot.objects.create(
        booking=booking, caravan=caravan, date=BOOKING_DATE, period=Period.P1
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BookedSlot.objects.create(
                booking=booking, caravan=caravan, date=BOOKING_DATE, period=Period.P1
            )


def test_inactive_slot_does_not_block(user, caravan):
    """An inactive row frees the slot; a later active row is allowed."""
    booking = make_booking(user, caravan)
    BookedSlot.objects.create(
        booking=booking,
        caravan=caravan,
        date=BOOKING_DATE,
        period=Period.P1,
        is_active=False,
    )
    # Allowed: the only active row for this key.
    BookedSlot.objects.create(
        booking=booking, caravan=caravan, date=BOOKING_DATE, period=Period.P1
    )
    # But a second active row collides.
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BookedSlot.objects.create(
                booking=booking, caravan=caravan, date=BOOKING_DATE, period=Period.P1
            )


def test_same_slot_on_different_caravan_is_free(user, caravan, other_caravan):
    """The same (date, period) on another caravan must remain bookable (§2.3)."""
    b1 = make_booking(user, caravan)
    b2 = make_booking(user, other_caravan)
    BookedSlot.objects.create(
        booking=b1, caravan=caravan, date=BOOKING_DATE, period=Period.P1
    )
    # No conflict — different caravan.
    BookedSlot.objects.create(
        booking=b2, caravan=other_caravan, date=BOOKING_DATE, period=Period.P1
    )
    assert BookedSlot.objects.filter(is_active=True, period=Period.P1).count() == 2


def test_different_periods_same_caravan_coexist(user, caravan):
    """P1/P2/P3 are independent slots on the same caravan/date."""
    booking = make_booking(user, caravan)
    for period in (Period.P1, Period.P2, Period.P3):
        BookedSlot.objects.create(
            booking=booking, caravan=caravan, date=BOOKING_DATE, period=period
        )
    assert booking.slots.filter(is_active=True).count() == 3
