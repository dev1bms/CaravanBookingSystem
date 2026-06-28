"""Seed the database with SiteSettings defaults and sample caravans.

Idempotent: safe to run repeatedly. Usage::

    python manage.py seed_caravans
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.caravans.models import Amenity, Caravan
from apps.core.models import SiteSettings

AMENITIES = [
    # (Arabic, English, icon)
    ("تكييف", "Air conditioning", "❄️"),
    ("مطبخ", "Kitchen", "🍳"),
    ("إطلالة بحرية", "Sea view", "🌊"),
    ("إطلالة جبلية", "Mountain view", "⛰️"),
    ("واي فاي", "Wi-Fi", "📶"),
    ("موقف سيارات", "Parking", "🅿️"),
    ("شواء", "BBQ", "🔥"),
    ("حمام خاص", "Private bathroom", "🚿"),
    ("حديقة", "Garden", "🌳"),
    ("تلفاز", "TV", "📺"),
]

# (Arabic name, English name, location, amenity English keys)
CARAVANS = [
    ("كرفان النسيم", "Al Naseem Caravan", "Ittin, Salalah", ["Air conditioning", "Sea view", "Wi-Fi", "Parking"]),
    ("كرفان الخريف", "Al Khareef Caravan", "Ayn Razat, Salalah", ["Air conditioning", "Mountain view", "BBQ", "Garden"]),
    ("كرفان الشلال", "Al Shallal Caravan", "Ayn Athum, Salalah", ["Kitchen", "Mountain view", "Wi-Fi", "Private bathroom"]),
    ("كرفان المرجان", "Al Marjan Caravan", "Al Mughsail, Salalah", ["Air conditioning", "Sea view", "Parking", "TV"]),
    ("كرفان الواحة", "Al Waha Caravan", "Salalah Tourism Street", ["Kitchen", "Wi-Fi", "Garden", "BBQ"]),
    ("كرفان السحاب", "Al Sahab Caravan", "Jabal Samhan, Salalah", ["Mountain view", "Private bathroom", "Parking"]),
    ("كرفان اللبان", "Al Luban Caravan", "Al Haffa, Salalah", ["Air conditioning", "Sea view", "Kitchen", "TV"]),
    ("كرفان الضباب", "Al Dabab Caravan", "Ayn Sahalnoot, Salalah", ["Mountain view", "Garden", "Wi-Fi", "BBQ"]),
    ("كرفان الرمال", "Al Rimal Caravan", "Al Mughsail Beach, Salalah", ["Sea view", "Parking", "Private bathroom"]),
    ("كرفان الجبل الأخضر", "Green Mountain Caravan", "Tawi Atair, Salalah", ["Air conditioning", "Mountain view", "Kitchen", "Garden", "Wi-Fi"]),
]


class Command(BaseCommand):
    help = "Seed SiteSettings defaults, amenities and sample caravans."

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. SiteSettings singleton (uses model defaults: 20 / 50 / 10, hold 30).
        settings = SiteSettings.load()
        if not settings.whatsapp_number:
            settings.whatsapp_number = "96890000000"
            settings.contact_phone = "96890000000"
            settings.contact_email = "info@caravanday.example"
            settings.bank_details = (
                "Bank Muscat\nAccount name: Caravan Day\n"
                "Account no: 0000-0000-0000\nIBAN: OM00 0000 0000 0000 0000 00"
            )
            settings.save()
        self.stdout.write(self.style.SUCCESS("SiteSettings ready."))

        # 2. Amenities.
        amenity_by_en = {}
        for name_ar, name_en, icon in AMENITIES:
            amenity, _created = Amenity.objects.get_or_create(
                name_en=name_en, defaults={"name": name_ar, "icon": icon}
            )
            amenity_by_en[name_en] = amenity
        self.stdout.write(self.style.SUCCESS(f"{len(amenity_by_en)} amenities ready."))

        # 3. Caravans.
        created = 0
        for name_ar, name_en, location, amenity_keys in CARAVANS:
            slug = slugify(name_en)
            caravan, was_created = Caravan.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name_ar,
                    "name_en": name_en,
                    "location": location,
                    "description": f"كرفان مريح في {location} مثالي لموسم خريف صلالة.",
                    "description_en": f"A comfortable caravan in {location}, ideal for the Salalah Khareef season.",
                    "is_active": True,
                },
            )
            if was_created:
                caravan.amenities.set(
                    [amenity_by_en[k] for k in amenity_keys if k in amenity_by_en]
                )
                created += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Caravans ready ({created} created, {len(CARAVANS) - created} already existed)."
            )
        )
