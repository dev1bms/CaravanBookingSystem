"""Phase 9 — exhaustive booking lifecycle + deposit transitions (§2.5, §2.6)."""

import pytest

from apps.bookings.exceptions import InvalidTransition
from apps.bookings.models import (
    BookingStatus,
    BookingType,
    DepositStatus,
    PaymentMethod,
    Period,
)
from apps.bookings.services import create_booking

from .conftest import BOOKING_DATE

pytestmark = pytest.mark.django_db


def _book(user, caravan):
    return create_booking(
        user=user,
        caravan=caravan,
        date=BOOKING_DATE,
        booking_type=BookingType.PERIOD,
        period=Period.P1,
        customer_name="C",
        customer_phone="1",
        payment_method=PaymentMethod.CASH,
    )


def _active_slots(booking):
    return booking.slots.filter(is_active=True).count()


# -- allowed transitions ---------------------------------------------------- #
def test_pending_to_confirmed_keeps_slots(user, caravan):
    b = _book(user, caravan)
    b.confirm()
    assert b.status == BookingStatus.CONFIRMED
    assert b.hold_expires_at is None
    assert _active_slots(b) == 1


def test_pending_to_rejected_frees_slots(user, caravan):
    b = _book(user, caravan)
    b.reject()
    assert b.status == BookingStatus.REJECTED
    assert _active_slots(b) == 0


def test_pending_to_cancelled_frees_slots(user, caravan):
    b = _book(user, caravan)
    b.cancel()
    assert b.status == BookingStatus.CANCELLED
    assert _active_slots(b) == 0


def test_confirmed_to_cancelled_frees_slots(user, caravan):
    b = _book(user, caravan)
    b.confirm()
    b.cancel()
    assert b.status == BookingStatus.CANCELLED
    assert _active_slots(b) == 0


def test_confirmed_to_completed_frees_slots(user, caravan):
    b = _book(user, caravan)
    b.confirm()
    b.complete()
    assert b.status == BookingStatus.COMPLETED
    assert _active_slots(b) == 0


def test_freeing_slots_reopens_availability(user, caravan):
    from apps.bookings.services import taken_periods

    b = _book(user, caravan)
    assert Period.P1 in taken_periods(caravan, BOOKING_DATE)
    b.reject()
    assert Period.P1 not in taken_periods(caravan, BOOKING_DATE)


# -- forbidden transitions -------------------------------------------------- #
@pytest.mark.parametrize(
    "setup,action",
    [
        ("confirm", "confirm"),   # CONFIRMED -> confirm
        ("confirm", "reject"),    # CONFIRMED -> reject
        ("none", "complete"),     # PENDING -> complete
        ("reject", "cancel"),     # REJECTED -> cancel
        ("reject", "confirm"),    # REJECTED -> confirm
    ],
)
def test_forbidden_transitions_raise(user, caravan, setup, action):
    b = _book(user, caravan)
    if setup == "confirm":
        b.confirm()
    elif setup == "reject":
        b.reject()
    with pytest.raises(InvalidTransition):
        getattr(b, action)()


# -- deposit lifecycle (§2.6) ----------------------------------------------- #
def test_refund_after_completed(user, caravan):
    b = _book(user, caravan)
    b.confirm()
    b.complete()
    b.refund_deposit()
    assert b.deposit_status == DepositStatus.REFUNDED


def test_forfeit_after_completed(user, caravan):
    b = _book(user, caravan)
    b.confirm()
    b.complete()
    b.forfeit_deposit()
    assert b.deposit_status == DepositStatus.FORFEITED


def test_deposit_settlement_before_completed_is_forbidden(user, caravan):
    b = _book(user, caravan)  # PENDING, deposit HELD
    with pytest.raises(InvalidTransition):
        b.refund_deposit()
    with pytest.raises(InvalidTransition):
        b.forfeit_deposit()
    assert b.deposit_status == DepositStatus.HELD
