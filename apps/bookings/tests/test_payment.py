"""Phase 5 — payment flow + WhatsApp link + admin confirm/reject (GATE 5)."""

import pytest
from django.urls import reverse

from apps.bookings.models import (
    BookingStatus,
    BookingType,
    PaymentMethod,
    Period,
)
from apps.bookings.services import confirm, create_booking, reject
from apps.core.models import SiteSettings

from .conftest import BOOKING_DATE

pytestmark = pytest.mark.django_db


def _make_pending(user, caravan):
    return create_booking(
        user=user,
        caravan=caravan,
        date=BOOKING_DATE,
        booking_type=BookingType.PERIOD,
        period=Period.P1,
        customer_name="Customer",
        customer_phone="96890000000",
        payment_method=PaymentMethod.CASH,
    )


def test_create_redirects_to_payment(client, user, caravan):
    client.force_login(user)
    r = client.post(
        reverse("bookings:create", args=[caravan.slug]),
        {
            "date": BOOKING_DATE.isoformat(),
            "selection": "P1",
            "customer_name": "Customer",
            "customer_phone": "96890000000",
        },
    )
    assert r.status_code == 302
    assert "/payment/" in r.url


def test_payment_sets_method_and_redirects_to_summary(client, user, caravan):
    booking = _make_pending(user, caravan)
    client.force_login(user)

    assert client.get(reverse("bookings:payment", args=[booking.pk])).status_code == 200

    r = client.post(
        reverse("bookings:payment", args=[booking.pk]),
        {"payment_method": PaymentMethod.BANK_TRANSFER},
    )
    assert r.status_code == 302
    assert r.url == reverse("bookings:detail", args=[booking.pk])
    booking.refresh_from_db()
    assert booking.payment_method == PaymentMethod.BANK_TRANSFER
    assert booking.status == BookingStatus.PENDING  # still pending, awaiting admin


def test_summary_shows_correct_wa_me_link(client, user, caravan):
    site = SiteSettings.load()
    site.whatsapp_number = "968 9000 1234"  # spaces should be stripped to digits
    site.save()
    booking = _make_pending(user, caravan)

    client.force_login(user)
    r = client.get(reverse("bookings:detail", args=[booking.pk]))
    assert r.status_code == 200
    assert b"wa.me/96890001234" in r.content
    # Prefilled message references the booking.
    assert b"text=" in r.content


def test_payment_is_owner_only(client, user, caravan):
    from django.contrib.auth import get_user_model

    booking = _make_pending(user, caravan)
    intruder = get_user_model().objects.create_user(
        username="intruder", password="pw", phone="1"
    )
    client.force_login(intruder)
    assert client.get(reverse("bookings:payment", args=[booking.pk])).status_code == 404


def test_admin_confirm_keeps_slots_active(user, caravan):
    booking = _make_pending(user, caravan)
    confirm(booking)
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED
    assert booking.hold_expires_at is None
    assert booking.slots.filter(is_active=True).count() == 1  # slot stays locked


def test_admin_reject_frees_slots(user, caravan):
    booking = _make_pending(user, caravan)
    reject(booking)
    booking.refresh_from_db()
    assert booking.status == BookingStatus.REJECTED
    assert booking.slots.filter(is_active=True).count() == 0  # freed
