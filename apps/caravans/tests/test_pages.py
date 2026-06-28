"""Phase 2 — public read-only pages render without errors."""

import pytest
from django.urls import reverse

from apps.caravans.models import Amenity, Caravan

pytestmark = pytest.mark.django_db


@pytest.fixture
def caravan():
    caravan = Caravan.objects.create(
        name="كرفان تجريبي",
        name_en="Test Caravan",
        slug="test-caravan",
        location="Salalah",
        description="وصف عربي",
        description_en="English description",
        is_active=True,
    )
    caravan.amenities.add(
        Amenity.objects.create(name="تكييف", name_en="Air conditioning", icon="❄️")
    )
    return caravan


def test_home_renders_rtl(client, caravan):
    r = client.get(reverse("core:home"))
    assert r.status_code == 200
    assert b'dir="rtl"' in r.content  # Arabic is the default


def test_list_shows_caravan(client, caravan):
    r = client.get(reverse("caravans:list"))
    assert r.status_code == 200
    assert "كرفان تجريبي".encode() in r.content  # Arabic name by default


def test_detail_renders(client, caravan):
    r = client.get(caravan.get_absolute_url())
    assert r.status_code == 200
    assert b"Amenities" in r.content


def test_inactive_caravan_is_hidden(client):
    hidden = Caravan.objects.create(
        name="مخفي", name_en="Hidden", slug="hidden", is_active=False
    )
    assert client.get(hidden.get_absolute_url()).status_code == 404


def test_contact_renders(client):
    r = client.get(reverse("core:contact"))
    assert r.status_code == 200


def test_language_switch_to_english(client, caravan):
    client.post("/i18n/setlang/", {"language": "en", "next": "/caravans/"})
    r = client.get(reverse("caravans:list"))
    assert b'dir="ltr"' in r.content
    assert b"Test Caravan" in r.content  # English name after switch


def test_arabic_is_default(client, caravan):
    """No language cookie -> Arabic RTL UI with Arabic translations (GATE 8)."""
    r = client.get(reverse("caravans:list"))
    assert b'dir="rtl"' in r.content
    assert "كرفاناتنا".encode() in r.content  # "Our caravans" translated to Arabic
