"""Core models for Caravan Day."""

from decimal import Decimal

from django.db import models
from django.utils.translation import gettext_lazy as _

# OMR is a 3-decimal currency (1 rial = 1000 baisa).
MONEY_MAX_DIGITS = 8
MONEY_DECIMAL_PLACES = 3


class SiteSettings(models.Model):
    """Singleton holding site-wide configuration and pricing.

    Always stored in a single row (``pk=1``). Use :meth:`load` to fetch it.
    Money values are :class:`~decimal.Decimal` (never float). Defaults follow
    the build contract: 20 / 50 / 10 OMR and a 30-minute booking hold.
    """

    # Pricing (admin-editable).
    price_period = models.DecimalField(
        _("price per period (OMR)"),
        max_digits=MONEY_MAX_DIGITS,
        decimal_places=MONEY_DECIMAL_PLACES,
        default=Decimal("20.000"),
    )
    price_full_day = models.DecimalField(
        _("price per full day (OMR)"),
        max_digits=MONEY_MAX_DIGITS,
        decimal_places=MONEY_DECIMAL_PLACES,
        default=Decimal("50.000"),
    )
    deposit_amount = models.DecimalField(
        _("deposit (OMR)"),
        max_digits=MONEY_MAX_DIGITS,
        decimal_places=MONEY_DECIMAL_PLACES,
        default=Decimal("10.000"),
    )

    # Contact / social.
    whatsapp_number = models.CharField(_("WhatsApp number"), max_length=20, blank=True)
    instagram_url = models.URLField(_("Instagram URL"), blank=True)
    tiktok_url = models.URLField(_("TikTok URL"), blank=True)
    contact_email = models.EmailField(_("contact email"), blank=True)
    contact_phone = models.CharField(_("contact phone"), max_length=20, blank=True)
    bank_details = models.TextField(
        _("bank transfer details"),
        blank=True,
        help_text=_("Shown to customers who choose bank transfer."),
    )

    # Booking policy.
    hold_minutes = models.PositiveIntegerField(
        _("hold window (minutes)"),
        default=30,
        help_text=_("Minutes a PENDING booking holds its slots before release."),
    )

    class Meta:
        verbose_name = _("site settings")
        verbose_name_plural = _("site settings")

    def __str__(self) -> str:
        return "Site settings"

    def save(self, *args, **kwargs):
        # Enforce the singleton: there is only ever row 1.
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        # The singleton must not be deleted.
        pass

    @classmethod
    def load(cls) -> "SiteSettings":
        """Return the singleton row, creating it with defaults if needed."""
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj
