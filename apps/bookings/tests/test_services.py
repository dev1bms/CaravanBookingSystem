"""Phase 3 — booking engine behaviour (build contract GATE 3).

Covers: (a) single-period blocks only that period, (b) full-day blocks all three,
(c) full-day conflicts with an existing single period (and rolls back cleanly),
(d) same period on another caravan stays free, (e) concurrency — two parallel
bookings, exactly one wins, (f) expired holds release their slots.
"""

import threading
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.utils import timezone

from apps.bookings.exceptions import BookingConflict
from apps.bookings.models import (
    BookedSlot,
    Booking,
    BookingStatus,
    BookingType,
    PaymentMethod,
    Period,
)
from apps.bookings.services import (
    available_caravans,
    available_periods,
    create_booking,
    release_expired_holds,
    taken_periods,
)

from .conftest import BOOKING_DATE, make_booking  # noqa: F401

pytestmark = pytest.mark.django_db


def _book(user, caravan, *, booking_type=BookingType.PERIOD, period=Period.P1, **kw):
    return create_booking(
        user=user,
        caravan=caravan,
        date=BOOKING_DATE,
        booking_type=booking_type,
        period=period if booking_type == BookingType.PERIOD else None,
        customer_name="Test",
        customer_phone="96890000000",
        payment_method=PaymentMethod.CASH,
        **kw,
    )


# (a) ---------------------------------------------------------------------- #
def test_single_period_blocks_only_that_period(user, caravan):
    _book(user, caravan, period=Period.P1)
    assert taken_periods(caravan, BOOKING_DATE) == {Period.P1}
    assert available_periods(caravan, BOOKING_DATE) == [Period.P2, Period.P3]

    # P1 again -> conflict; P2 still bookable.
    with pytest.raises(BookingConflict):
        _book(user, caravan, period=Period.P1)
    _book(user, caravan, period=Period.P2)
    assert taken_periods(caravan, BOOKING_DATE) == {Period.P1, Period.P2}


# (b) ---------------------------------------------------------------------- #
def test_full_day_blocks_all_three(user, caravan):
    booking = _book(user, caravan, booking_type=BookingType.FULL_DAY)
    assert booking.slots.count() == 3
    assert taken_periods(caravan, BOOKING_DATE) == {Period.P1, Period.P2, Period.P3}
    assert available_periods(caravan, BOOKING_DATE) == []

    for period in (Period.P1, Period.P2, Period.P3):
        with pytest.raises(BookingConflict):
            _book(user, caravan, period=period)


# (c) ---------------------------------------------------------------------- #
def test_full_day_conflicts_with_existing_single_period(user, caravan):
    _book(user, caravan, period=Period.P2)  # occupy the day period
    with pytest.raises(BookingConflict):
        _book(user, caravan, booking_type=BookingType.FULL_DAY)

    # The failed full-day rolled back entirely: no P1/P3 orphan slots created.
    active = set(
        BookedSlot.objects.filter(caravan=caravan, date=BOOKING_DATE, is_active=True)
        .values_list("period", flat=True)
    )
    assert active == {Period.P2}
    assert Booking.objects.filter(caravan=caravan, date=BOOKING_DATE).count() == 1


# (d) ---------------------------------------------------------------------- #
def test_same_period_other_caravan_is_free(user, caravan, other_caravan):
    _book(user, caravan, period=Period.P1)
    # Booking P1 on `caravan` must NOT block P1 on `other_caravan` (Flow A).
    free = set(available_caravans(BOOKING_DATE, Period.P1).values_list("id", flat=True))
    assert caravan.id not in free       # busy
    assert other_caravan.id in free     # still free
    # And actually booking the same period on the other caravan succeeds.
    _book(user, other_caravan, period=Period.P1)
    assert taken_periods(caravan, BOOKING_DATE) == {Period.P1}
    assert taken_periods(other_caravan, BOOKING_DATE) == {Period.P1}


# pricing ------------------------------------------------------------------ #
def test_pricing_and_hold_are_set(user, caravan):
    period_booking = _book(user, caravan, period=Period.P1)
    assert period_booking.total_price == Decimal("20.000")
    assert period_booking.deposit_amount == Decimal("10.000")
    assert period_booking.status == BookingStatus.PENDING
    assert period_booking.hold_expires_at is not None

    # Full day on a different date (so it doesn't collide with the P1 above).
    full_day = create_booking(
        user=user,
        caravan=caravan,
        date=date(2026, 7, 16),
        booking_type=BookingType.FULL_DAY,
        period=None,
        customer_name="x",
        customer_phone="1",
        payment_method=PaymentMethod.CASH,
    )
    assert full_day.total_price == Decimal("50.000")


def test_invalid_period_raises_value_error(user, caravan):
    with pytest.raises(ValueError):
        create_booking(
            user=user,
            caravan=caravan,
            date=BOOKING_DATE,
            booking_type=BookingType.PERIOD,
            period="NOPE",
            customer_name="x",
            customer_phone="1",
            payment_method=PaymentMethod.CASH,
        )


# (f) ---------------------------------------------------------------------- #
def test_expired_hold_releases_slots(user, caravan):
    booking = _book(user, caravan, period=Period.P1)
    assert Period.P1 in taken_periods(caravan, BOOKING_DATE)

    Booking.objects.filter(pk=booking.pk).update(
        hold_expires_at=timezone.now() - timedelta(minutes=1)
    )
    released = release_expired_holds()
    assert released == 1

    booking.refresh_from_db()
    assert booking.status == BookingStatus.CANCELLED
    assert Period.P1 not in taken_periods(caravan, BOOKING_DATE)  # slot freed


def test_unexpired_hold_is_not_released(user, caravan):
    _book(user, caravan, period=Period.P1)  # hold_expires_at in the future
    assert release_expired_holds() == 0
    assert Period.P1 in taken_periods(caravan, BOOKING_DATE)


# (e) concurrency ---------------------------------------------------------- #
@pytest.mark.django_db(transaction=True)
def test_two_parallel_bookings_exactly_one_wins():
    """Two threads race for the same slot — one succeeds, one BookingConflict."""
    User = get_user_model()
    caravan = _make_caravan()
    u1 = User.objects.create_user(username="race1", password="p", phone="1")
    u2 = User.objects.create_user(username="race2", password="p", phone="2")
    day = date(2026, 7, 20)

    results: dict[str, str] = {}
    barrier = threading.Barrier(2)

    def attempt(key, user):
        try:
            barrier.wait(timeout=5)
            create_booking(
                user=user,
                caravan=caravan,
                date=day,
                booking_type=BookingType.PERIOD,
                period=Period.P1,
                customer_name="race",
                customer_phone="1",
                payment_method=PaymentMethod.CASH,
            )
            results[key] = "ok"
        except BookingConflict:
            results[key] = "conflict"
        except Exception as exc:  # pragma: no cover - surfaces unexpected failures
            results[key] = f"error:{type(exc).__name__}:{exc}"
        finally:
            connection.close()

    threads = [
        threading.Thread(target=attempt, args=("a", u1)),
        threading.Thread(target=attempt, args=("b", u2)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results.values()) == ["conflict", "ok"], results
    # Exactly one active slot and one surviving booking (loser fully rolled back).
    assert (
        BookedSlot.objects.filter(
            caravan=caravan, date=day, period=Period.P1, is_active=True
        ).count()
        == 1
    )
    assert Booking.objects.filter(caravan=caravan, date=day).count() == 1


def _make_caravan():
    from apps.caravans.models import Caravan

    return Caravan.objects.create(
        name="سباق", name_en="Race Caravan", slug="race-caravan"
    )
