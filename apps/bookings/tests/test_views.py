"""Phase 3 — booking flow web views (Flow B + availability + Flow A)."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.bookings.models import Booking, BookingStatus, Period
from apps.caravans.models import Caravan

from .conftest import BOOKING_DATE

pytestmark = pytest.mark.django_db
User = get_user_model()


@pytest.fixture
def caravan():
    return Caravan.objects.create(name="ك", name_en="Web Caravan", slug="web-caravan")


@pytest.fixture
def customer():
    return User.objects.create_user(username="cust", password="pw", phone="96890000000")


def _post_data(selection="P1"):
    return {
        "date": BOOKING_DATE.isoformat(),
        "selection": selection,
        "customer_name": "Web Tester",
        "customer_phone": "96890000000",
    }


def test_booking_page_requires_login(client, caravan):
    r = client.get(reverse("bookings:create", args=[caravan.slug]))
    assert r.status_code == 302
    assert "/accounts/login/" in r.url


def test_create_booking_via_web(client, caravan, customer):
    client.force_login(customer)
    r = client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("P1"))
    booking = Booking.objects.get(user=customer, caravan=caravan)
    assert r.status_code == 302
    assert r.url == reverse("bookings:payment", args=[booking.pk])  # Phase 5: payment step
    assert booking.status == BookingStatus.PENDING
    assert booking.periods == [Period.P1]
    assert booking.hold_expires_at is not None


def test_full_day_booking_via_web(client, caravan, customer):
    client.force_login(customer)
    client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("FULL_DAY"))
    booking = Booking.objects.get(user=customer, caravan=caravan)
    assert booking.is_full_day
    assert booking.slots.count() == 3


def test_conflict_shows_alternatives(client, caravan, customer):
    # First customer books P1.
    other = User.objects.create_user(username="first", password="pw", phone="1")
    client.force_login(other)
    client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("P1"))

    # Second customer tries the same slot -> conflict page, no new booking.
    client.force_login(customer)
    client.cookies["django_language"] = "en"  # assert the English conflict message
    r = client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("P1"))
    assert r.status_code == 200
    assert b"just booked" in r.content
    assert not Booking.objects.filter(user=customer).exists()


def test_availability_endpoint_reflects_bookings(client, caravan, customer):
    client.cookies["django_language"] = "en"  # assert English "Available"/"Booked"
    url = reverse("caravans:availability", args=[caravan.slug])
    # Before booking: P1 available.
    r = client.get(url, {"date": BOOKING_DATE.isoformat()})
    assert r.status_code == 200
    assert b"Available" in r.content

    # Book P1, then it should read as Booked.
    client.force_login(customer)
    client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("P1"))
    r = client.get(url, {"date": BOOKING_DATE.isoformat()})
    assert b"Booked" in r.content


def test_summary_is_owner_only(client, caravan, customer):
    client.force_login(customer)
    client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("P1"))
    booking = Booking.objects.get(user=customer)

    intruder = User.objects.create_user(username="intruder", password="pw", phone="2")
    client.force_login(intruder)
    assert client.get(reverse("bookings:detail", args=[booking.pk])).status_code == 404


def test_flow_a_filter_excludes_busy_caravan(client, caravan, customer):
    Caravan.objects.create(name="مجاني", name_en="Free Caravan", slug="free-caravan")
    client.force_login(customer)
    client.post(reverse("bookings:create", args=[caravan.slug]), _post_data("P1"))

    # Render in English so the distinct English names are asserted unambiguously.
    client.cookies["django_language"] = "en"
    r = client.get(reverse("caravans:list"), {"date": BOOKING_DATE.isoformat(), "period": "P1"})
    assert r.status_code == 200
    assert b"Free Caravan" in r.content       # free for P1
    assert b"Web Caravan" not in r.content    # busy for P1 (excluded)
