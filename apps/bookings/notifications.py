"""WhatsApp notifications — manual ``wa.me`` link MVP (build contract Phase 5/6).

The manual link is the MVP: it opens WhatsApp with a prefilled message. Phase 6
generalises message templating; the automated Business API / Twilio transport is
deferred and would implement the same message builders behind a Notifier.
"""

from urllib.parse import quote

from django.utils.translation import gettext as _


def _digits(number: str | None) -> str:
    return "".join(ch for ch in (number or "") if ch.isdigit())


def wa_me_link(number: str | None, text: str) -> str:
    """Build a ``https://wa.me/<number>?text=...`` link, or "" if no number."""
    digits = _digits(number)
    if not digits:
        return ""
    return f"https://wa.me/{digits}?text={quote(text)}"


def booking_request_message(booking) -> str:
    """Message the customer sends to the business to request confirmation."""
    slots = "، ".join(booking.period_labels)
    lines = [
        _("New booking request — Caravan Day"),
        f"{_('Ref')}: #{booking.pk}",
        f"{_('Caravan')}: {booking.caravan.display_name}",
        f"{_('Date')}: {booking.date:%Y-%m-%d}",
        f"{_('Time slot')}: {slots}",
        f"{_('Total')}: {booking.total_price} {_('OMR')}",
        f"{_('Deposit')}: {booking.deposit_amount} {_('OMR')}",
        f"{_('Payment')}: {booking.get_payment_method_display()}",
        f"{_('Name')}: {booking.customer_name}",
        f"{_('Phone')}: {booking.customer_phone}",
    ]
    return "\n".join(lines)


def booking_request_link(booking, site) -> str:
    """wa.me link to send the booking request to the business number."""
    return wa_me_link(site.whatsapp_number, booking_request_message(booking))
