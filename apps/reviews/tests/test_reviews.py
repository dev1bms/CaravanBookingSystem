"""Phase 7 — reviews: post-COMPLETED only, one per booking, moderation (GATE 7)."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.bookings.models import BookingType, PaymentMethod, Period
from apps.bookings.services import create_booking
from apps.caravans.models import Caravan
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db
User = get_user_model()
BOOKING_DATE = date(2026, 7, 15)


@pytest.fixture
def user():
    return User.objects.create_user(username="guest", password="pw", phone="96890000000")


@pytest.fixture
def caravan():
    return Caravan.objects.create(name="كرفان التقييم", name_en="Review Caravan", slug="review-caravan")


def _book(user, caravan, booking_date=BOOKING_DATE):
    return create_booking(
        user=user,
        caravan=caravan,
        date=booking_date,
        booking_type=BookingType.PERIOD,
        period=Period.P1,
        customer_name="Guest",
        customer_phone="96890000000",
        payment_method=PaymentMethod.CASH,
    )


def _completed(user, caravan, booking_date=BOOKING_DATE):
    booking = _book(user, caravan, booking_date)
    booking.confirm()
    booking.complete()
    return booking


def test_cannot_review_before_completed(client, user, caravan):
    booking = _book(user, caravan)  # PENDING
    client.force_login(user)
    r = client.post(reverse("reviews:create", args=[booking.pk]), {"rating": 5, "comment": "x"})
    assert r.status_code == 302
    assert not Review.objects.filter(booking=booking).exists()


def test_review_after_completed_is_unapproved(client, user, caravan):
    booking = _completed(user, caravan)
    client.force_login(user)
    r = client.post(reverse("reviews:create", args=[booking.pk]), {"rating": 4, "comment": "Great stay"})
    assert r.status_code == 302
    review = Review.objects.get(booking=booking)
    assert review.rating == 4
    assert review.is_approved is False
    assert review.caravan == caravan


def test_one_review_per_booking(client, user, caravan):
    booking = _completed(user, caravan)
    Review.objects.create(booking=booking, caravan=caravan, rating=5, comment="first")
    client.force_login(user)
    r = client.post(reverse("reviews:create", args=[booking.pk]), {"rating": 1, "comment": "second"})
    assert r.status_code == 302
    assert Review.objects.filter(booking=booking).count() == 1


def test_review_owner_only(client, user, caravan):
    booking = _completed(user, caravan)
    intruder = User.objects.create_user(username="intruder", password="pw", phone="2")
    client.force_login(intruder)
    assert client.get(reverse("reviews:create", args=[booking.pk])).status_code == 404


def test_unapproved_hidden_then_approved_shown(client, user, caravan):
    booking = _completed(user, caravan)
    review = Review.objects.create(
        booking=booking, caravan=caravan, rating=5, comment="Amazing unique stay", is_approved=False
    )

    detail = client.get(caravan.get_absolute_url())
    assert b"Amazing unique stay" not in detail.content
    assert caravan.average_rating() is None

    review.is_approved = True
    review.save()
    detail2 = client.get(caravan.get_absolute_url())
    assert b"Amazing unique stay" in detail2.content
    assert caravan.average_rating() == 5
