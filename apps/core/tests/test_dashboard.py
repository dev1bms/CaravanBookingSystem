"""Phase 8 — staff dashboard operational loop (GATE 8)."""

from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.bookings.models import (
    BookingStatus,
    BookingType,
    DepositStatus,
    PaymentMethod,
    Period,
)
from apps.bookings.services import create_booking
from apps.caravans.models import Caravan
from apps.core.models import SiteSettings
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db
User = get_user_model()
BOOKING_DATE = date(2026, 7, 15)


@pytest.fixture
def staff():
    return User.objects.create_user("staff", password="pw", phone="1", is_staff=True)


@pytest.fixture
def customer():
    return User.objects.create_user("cust", password="pw", phone="2")


@pytest.fixture
def caravan():
    return Caravan.objects.create(name="لوحة", name_en="Dash Caravan", slug="dash-caravan")


def _booking(customer, caravan):
    return create_booking(
        user=customer,
        caravan=caravan,
        date=BOOKING_DATE,
        booking_type=BookingType.PERIOD,
        period=Period.P1,
        customer_name="Cust",
        customer_phone="96890000000",
        payment_method=PaymentMethod.CASH,
    )


def test_dashboard_requires_staff(client, customer):
    client.force_login(customer)
    assert client.get(reverse("dashboard:home")).status_code == 403


def test_dashboard_redirects_anonymous(client):
    r = client.get(reverse("dashboard:home"))
    assert r.status_code == 302
    assert "/accounts/login/" in r.url


def test_dashboard_home_renders_for_staff(client, staff):
    client.force_login(staff)
    client.cookies["django_language"] = "en"  # assert English heading
    r = client.get(reverse("dashboard:home"))
    assert r.status_code == 200
    assert b"Staff dashboard" in r.content


def test_full_operational_loop(client, staff, customer, caravan):
    """confirm -> complete -> refund deposit, all from the dashboard (GATE 8)."""
    booking = _booking(customer, caravan)
    client.force_login(staff)

    client.post(reverse("dashboard:booking_action", args=[booking.pk, "confirm"]))
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED

    client.post(reverse("dashboard:booking_action", args=[booking.pk, "complete"]))
    booking.refresh_from_db()
    assert booking.status == BookingStatus.COMPLETED

    client.post(reverse("dashboard:booking_action", args=[booking.pk, "refund"]))
    booking.refresh_from_db()
    assert booking.deposit_status == DepositStatus.REFUNDED


def test_invalid_transition_is_handled(client, staff, customer, caravan):
    """Refunding a still-PENDING booking shows an error, doesn't crash."""
    booking = _booking(customer, caravan)
    client.force_login(staff)
    r = client.post(
        reverse("dashboard:booking_action", args=[booking.pk, "refund"]),
        follow=True,
    )
    assert r.status_code == 200
    booking.refresh_from_db()
    assert booking.deposit_status == DepositStatus.HELD  # unchanged


def test_caravan_toggle(client, staff, caravan):
    client.force_login(staff)
    client.post(reverse("dashboard:caravan_toggle", args=[caravan.pk]))
    caravan.refresh_from_db()
    assert caravan.is_active is False


def test_settings_update(client, staff):
    client.force_login(staff)
    r = client.post(
        reverse("dashboard:settings"),
        {
            "price_period": "25.000",
            "price_full_day": "60.000",
            "deposit_amount": "15.000",
            "hold_minutes": "45",
            "whatsapp_number": "96890001234",
            "contact_phone": "",
            "contact_email": "",
            "instagram_url": "",
            "tiktok_url": "",
            "bank_details": "IBAN OM00",
        },
    )
    assert r.status_code == 302
    site = SiteSettings.load()
    assert site.price_period == Decimal("25.000")
    assert site.hold_minutes == 45
    assert site.whatsapp_number == "96890001234"


def test_review_moderation(client, staff, customer, caravan):
    booking = _booking(customer, caravan)
    booking.confirm()
    booking.complete()
    review = Review.objects.create(booking=booking, caravan=caravan, rating=5, comment="x")
    client.force_login(staff)
    client.post(reverse("dashboard:review_action", args=[review.pk, "approve"]))
    review.refresh_from_db()
    assert review.is_approved is True
