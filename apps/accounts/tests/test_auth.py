"""Phase 4 — accounts: signup, login, logout, customer area (GATE 4)."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.caravans.models import Caravan

pytestmark = pytest.mark.django_db
User = get_user_model()

BOOKING_DATE = date(2026, 7, 15)


@pytest.fixture
def caravan():
    return Caravan.objects.create(name="كرفان الحساب", name_en="Account Caravan", slug="account-caravan")


def _signup(client, username="newuser"):
    return client.post(
        reverse("accounts:signup"),
        {
            "username": username,
            "first_name": "New Customer",
            "phone": "96890000001",
            "email": "",
            "whatsapp": "",
            "password1": "Str0ngPass!23",
            "password2": "Str0ngPass!23",
        },
    )


def test_signup_creates_user_and_logs_in(client):
    r = _signup(client)
    assert r.status_code == 302
    assert r.url == reverse("accounts:account")
    user = User.objects.get(username="newuser")
    assert user.phone == "96890000001"
    # Session is authenticated.
    assert client.get(reverse("accounts:account")).status_code == 200


def test_signup_requires_phone(client):
    r = client.post(
        reverse("accounts:signup"),
        {
            "username": "nophone",
            "first_name": "No Phone",
            "phone": "",
            "password1": "Str0ngPass!23",
            "password2": "Str0ngPass!23",
        },
    )
    assert r.status_code == 200  # re-rendered with errors
    assert not User.objects.filter(username="nophone").exists()


def test_account_requires_login(client):
    r = client.get(reverse("accounts:account"))
    assert r.status_code == 302
    assert "/accounts/login/" in r.url


def test_login_and_logout(client):
    User.objects.create_user(username="bob", password="Str0ngPass!23", phone="1")
    r = client.post(reverse("accounts:login"), {"username": "bob", "password": "Str0ngPass!23"})
    assert r.status_code == 302
    assert client.get(reverse("accounts:account")).status_code == 200
    # Logout (POST required in modern Django).
    client.post(reverse("accounts:logout"))
    assert client.get(reverse("accounts:account")).status_code == 302


def test_register_book_then_see_in_account(client, caravan):
    """GATE 4: register -> book -> the booking shows in the customer area."""
    client.cookies["django_language"] = "en"  # assert English status labels
    _signup(client)  # registered + logged in
    r = client.post(
        reverse("bookings:create", args=[caravan.slug]),
        {
            "date": BOOKING_DATE.isoformat(),
            "selection": "P1",
            "customer_name": "New Customer",
            "customer_phone": "96890000001",
        },
    )
    assert r.status_code == 302

    page = client.get(reverse("accounts:account"))
    assert page.status_code == 200
    assert b"Account Caravan" in page.content  # caravan (English, cookie=en) listed
    assert b"Pending" in page.content          # status shown
    assert b"Held" in page.content             # deposit status shown
