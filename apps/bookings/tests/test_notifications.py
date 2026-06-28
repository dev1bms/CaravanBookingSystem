"""Phase 6 — centralised WhatsApp message templating + links (GATE 6)."""

import pytest
from django.utils.translation import override

from apps.bookings.models import BookingType, PaymentMethod, Period
from apps.bookings.notifications import (
    booking_request_link,
    get_notifier,
    wa_me_link,
)
from apps.bookings.services import create_booking
from apps.core.models import SiteSettings

from .conftest import BOOKING_DATE

pytestmark = pytest.mark.django_db


@pytest.fixture
def booking(user, caravan):
    return create_booking(
        user=user,
        caravan=caravan,
        date=BOOKING_DATE,
        booking_type=BookingType.PERIOD,
        period=Period.P1,
        customer_name="Sara",
        customer_phone="968 9999 8888",
        payment_method=PaymentMethod.CASH,
    )


def test_wa_me_link_strips_to_digits():
    assert wa_me_link("968 9000 1234", "hi").startswith("https://wa.me/96890001234?text=")


def test_wa_me_link_empty_without_number():
    assert wa_me_link("", "hi") == ""
    assert wa_me_link(None, "hi") == ""


def test_confirmed_notification(booking):
    with override("en"):  # assert the English message deterministically
        note = get_notifier().booking_confirmed(booking)
        name = booking.caravan.display_name
    assert note.recipient == "968 9999 8888"
    assert "confirmed" in note.text.lower()
    assert f"#{booking.pk}" in note.text
    assert name in note.text
    assert note.link.startswith("https://wa.me/96899998888?text=")


def test_rejected_notification(booking):
    with override("en"):
        note = get_notifier().booking_rejected(booking)
    assert f"#{booking.pk}" in note.text
    assert "could not confirm" in note.text.lower()
    assert note.link.startswith("https://wa.me/96899998888?text=")


def test_message_is_arabic_by_default(booking):
    """With Arabic active, the message is in Arabic (i18n wired)."""
    with override("ar"):
        note = get_notifier().booking_confirmed(booking)
    assert "تم تأكيد" in note.text  # "confirmed" in Arabic


def test_request_link_targets_business_number(booking):
    site = SiteSettings.load()
    site.whatsapp_number = "96890000000"
    site.save()
    link = booking_request_link(booking, site)
    assert link.startswith("https://wa.me/96890000000?text=")
    assert f"%23{booking.pk}" in link or f"#{booking.pk}" in link  # ref (encoded or not)
