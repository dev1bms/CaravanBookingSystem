"""Shared fixtures and helpers for booking tests."""

from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.bookings.models import Booking
from apps.caravans.models import Caravan

User = get_user_model()

# A date within the Salalah Khareef season.
BOOKING_DATE = date(2026, 7, 15)


@pytest.fixture
def user(db):
    return User.objects.create_user(
        username="customer", password="pass12345", phone="96890000001"
    )


@pytest.fixture
def caravan(db):
    return Caravan.objects.create(name="كرفان ١", name_en="Caravan 1", slug="caravan-1")


@pytest.fixture
def other_caravan(db):
    return Caravan.objects.create(name="كرفان ٢", name_en="Caravan 2", slug="caravan-2")


def make_booking(user, caravan, *, booking_date=BOOKING_DATE, **kwargs):
    """Create a bare PENDING booking (without slots) for tests."""
    defaults = dict(
        user=user,
        caravan=caravan,
        date=booking_date,
        total_price=Decimal("20.000"),
        deposit_amount=Decimal("10.000"),
        customer_name="Test Customer",
        customer_phone="96890000001",
    )
    defaults.update(kwargs)
    return Booking.objects.create(**defaults)
