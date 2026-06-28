"""WhatsApp notifications (build contract Phase 5/6).

Centralised, provider-agnostic message templating. The MVP transport is a manual
``wa.me`` link (:class:`WhatsAppLinkNotifier`): it returns a :class:`Notification`
carrying both the message text (copy-paste friendly) and a link a human clicks to
send it. An automated transport (WhatsApp Business API / Twilio) can be added
later as another :class:`Notifier` implementing the same methods — it would send
the same message bodies and return a :class:`Notification` with a delivery id
instead of a link. Swap the active provider via :func:`get_notifier` (deferred).

Message direction:
* ``booking_request``   — customer → business (sent from the checkout/summary).
* ``booking_confirmed`` / ``booking_rejected`` — business → customer (sent by
  staff from the admin/dashboard on a status change).
"""

from dataclasses import dataclass
from urllib.parse import quote

from django.utils.translation import gettext as _


# --------------------------------------------------------------------------- #
# Low-level helpers
# --------------------------------------------------------------------------- #
def _digits(number: str | None) -> str:
    return "".join(ch for ch in (number or "") if ch.isdigit())


def wa_me_link(number: str | None, text: str) -> str:
    """Build a ``https://wa.me/<number>?text=...`` link, or "" if no number."""
    digits = _digits(number)
    if not digits:
        return ""
    return f"https://wa.me/{digits}?text={quote(text)}"


def _slots(booking) -> str:
    return "، ".join(booking.period_labels)


# --------------------------------------------------------------------------- #
# Message templates
# --------------------------------------------------------------------------- #
def booking_request_message(booking) -> str:
    """Customer → business: request confirmation for a new booking."""
    return "\n".join(
        [
            _("New booking request — Caravan Day"),
            f"{_('Ref')}: #{booking.pk}",
            f"{_('Caravan')}: {booking.caravan.display_name}",
            f"{_('Date')}: {booking.date:%Y-%m-%d}",
            f"{_('Time slot')}: {_slots(booking)}",
            f"{_('Total')}: {booking.total_price} {_('OMR')}",
            f"{_('Deposit')}: {booking.deposit_amount} {_('OMR')}",
            f"{_('Payment')}: {booking.get_payment_method_display()}",
            f"{_('Name')}: {booking.customer_name}",
            f"{_('Phone')}: {booking.customer_phone}",
        ]
    )


def booking_confirmed_message(booking) -> str:
    """Business → customer: booking confirmed."""
    return "\n".join(
        [
            _("Your Caravan Day booking is confirmed ✅"),
            f"{_('Ref')}: #{booking.pk}",
            f"{_('Caravan')}: {booking.caravan.display_name}",
            f"{_('Date')}: {booking.date:%Y-%m-%d}",
            f"{_('Time slot')}: {_slots(booking)}",
            _("We look forward to hosting you. See you in Salalah!"),
        ]
    )


def booking_rejected_message(booking) -> str:
    """Business → customer: booking could not be confirmed."""
    return "\n".join(
        [
            _("Update on your Caravan Day booking"),
            f"{_('Ref')}: #{booking.pk} — {booking.caravan.display_name}, {booking.date:%Y-%m-%d}",
            _(
                "Unfortunately we could not confirm this booking. Any deposit paid "
                "will be returned. Please contact us to find an alternative."
            ),
        ]
    )


# --------------------------------------------------------------------------- #
# Notifier interface + manual implementation
# --------------------------------------------------------------------------- #
@dataclass
class Notification:
    """The outcome of a notification request.

    For the manual transport, ``link`` is a wa.me URL to click. For an automated
    transport it would instead carry a provider message/delivery id.
    """

    recipient: str
    text: str
    link: str = ""


class Notifier:
    """Provider-agnostic notifier interface (see module docstring)."""

    def booking_confirmed(self, booking) -> Notification:  # pragma: no cover
        raise NotImplementedError

    def booking_rejected(self, booking) -> Notification:  # pragma: no cover
        raise NotImplementedError


class WhatsAppLinkNotifier(Notifier):
    """Manual MVP: produce wa.me links + copy text for a human to send."""

    def _to_customer(self, booking, text: str) -> Notification:
        return Notification(
            recipient=booking.customer_phone,
            text=text,
            link=wa_me_link(booking.customer_phone, text),
        )

    def booking_confirmed(self, booking) -> Notification:
        return self._to_customer(booking, booking_confirmed_message(booking))

    def booking_rejected(self, booking) -> Notification:
        return self._to_customer(booking, booking_rejected_message(booking))


# Active notifier. Swap here (or via settings) when an automated provider lands.
_notifier = WhatsAppLinkNotifier()


def get_notifier() -> Notifier:
    return _notifier


# --------------------------------------------------------------------------- #
# Convenience: the customer → business request link (used at checkout/summary)
# --------------------------------------------------------------------------- #
def booking_request_link(booking, site) -> str:
    """wa.me link to send the booking request to the business number."""
    return wa_me_link(site.whatsapp_number, booking_request_message(booking))
