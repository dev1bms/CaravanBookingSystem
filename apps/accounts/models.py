"""Account models for Caravan Day."""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """Site user.

    Extends Django's ``AbstractUser`` with the phone fields needed for the
    WhatsApp notification flow. ``phone`` is required for customers at the
    signup-form level (Phase 4); it is left blank-able at the database level so
    that ``createsuperuser`` and admin-created staff are not blocked.
    """

    phone = models.CharField(_("phone number"), max_length=20, blank=True)
    whatsapp = models.CharField(
        _("WhatsApp number"),
        max_length=20,
        blank=True,
        help_text=_("Leave empty to reuse the phone number."),
    )

    class Meta(AbstractUser.Meta):
        pass

    @property
    def whatsapp_number(self) -> str:
        """The number to use for WhatsApp links (falls back to ``phone``)."""
        return self.whatsapp or self.phone

    def __str__(self) -> str:
        full = self.get_full_name()
        return full or self.get_username()
