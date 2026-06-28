"""Caravan catalogue models for Caravan Day."""

from django.db import models
from django.db.models import Avg
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


def _is_english() -> bool:
    return (get_language() or "").startswith("en")


class Amenity(models.Model):
    """A feature a caravan can offer (AC, kitchen, sea view, ...).

    Names are stored bilingually: ``name`` is Arabic (UI default), ``name_en``
    is English.
    """

    name = models.CharField(_("name (Arabic)"), max_length=80)
    name_en = models.CharField(_("name (English)"), max_length=80)
    icon = models.CharField(
        _("icon"),
        max_length=60,
        blank=True,
        help_text=_("Optional emoji or CSS icon class."),
    )

    class Meta:
        verbose_name = _("amenity")
        verbose_name_plural = _("amenities")
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en or self.name

    @property
    def display_name(self) -> str:
        """Name in the active language (Arabic by default)."""
        return self.name_en if _is_english() else self.name


class Caravan(models.Model):
    """A bookable caravan."""

    name = models.CharField(_("name (Arabic)"), max_length=120)
    name_en = models.CharField(_("name (English)"), max_length=120)
    slug = models.SlugField(_("slug"), max_length=140, unique=True)
    description = models.TextField(_("description (Arabic)"), blank=True)
    description_en = models.TextField(_("description (English)"), blank=True)
    location = models.CharField(_("location"), max_length=255, blank=True)
    latitude = models.DecimalField(
        _("latitude"), max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        _("longitude"), max_digits=9, decimal_places=6, null=True, blank=True
    )
    amenities = models.ManyToManyField(
        Amenity, blank=True, related_name="caravans", verbose_name=_("amenities")
    )
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("caravan")
        verbose_name_plural = _("caravans")
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en or self.name

    @property
    def display_name(self) -> str:
        """Name in the active language (Arabic by default)."""
        return self.name_en if _is_english() else self.name

    @property
    def display_description(self) -> str:
        """Description in the active language (Arabic by default)."""
        if _is_english():
            return self.description_en or self.description
        return self.description or self.description_en

    def get_absolute_url(self) -> str:
        return reverse("caravans:detail", kwargs={"slug": self.slug})

    @property
    def primary_image(self):
        """The primary image, or the first available image, or ``None``."""
        images = list(self.images.all())
        for image in images:
            if image.is_primary:
                return image
        return images[0] if images else None

    def approved_reviews(self):
        """Public (approved) reviews for this caravan, newest first."""
        return self.reviews.filter(is_approved=True).order_by("-created_at")

    def average_rating(self):
        """Average of approved review ratings, or ``None`` if there are none."""
        return self.reviews.filter(is_approved=True).aggregate(avg=Avg("rating"))["avg"]


class CaravanImage(models.Model):
    """A photo attached to a caravan."""

    caravan = models.ForeignKey(
        Caravan, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(_("image"), upload_to="caravans/")
    is_primary = models.BooleanField(_("primary"), default=False)
    order = models.PositiveIntegerField(_("display order"), default=0)

    class Meta:
        verbose_name = _("caravan image")
        verbose_name_plural = _("caravan images")
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return f"Image #{self.pk} for {self.caravan}"
