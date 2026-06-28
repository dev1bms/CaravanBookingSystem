"""Payment providers (build contract Phase 5).

Only **manual** payment is implemented now: cash and bank transfer. The
:class:`PaymentProvider` interface is the extension seam for a real gateway
(Apple Pay via Thawani / Stripe) which can be added later WITHOUT touching the
booking flow — register a new provider in :data:`PROVIDERS`.

A gateway provider would override :meth:`PaymentProvider.is_manual` to ``False``
and implement an ``initiate(booking)`` returning a redirect/checkout URL. This
is intentionally NOT implemented yet (deferred per the contract).
"""

from django.utils.translation import gettext_lazy as _

from .models import PaymentMethod


class PaymentProvider:
    """Base interface for a payment method."""

    method: str = ""
    is_manual: bool = True
    requires_bank_details: bool = False

    def label(self) -> str:
        return dict(PaymentMethod.choices).get(self.method, self.method)

    def instructions(self, booking, site) -> str:
        """Customer-facing instructions for completing this payment."""
        return ""


class CashProvider(PaymentProvider):
    method = PaymentMethod.CASH

    def instructions(self, booking, site) -> str:
        return _("Pay the amount in cash when you arrive at the caravan.")


class BankTransferProvider(PaymentProvider):
    method = PaymentMethod.BANK_TRANSFER
    requires_bank_details = True

    def instructions(self, booking, site) -> str:
        return site.bank_details or _("Bank details will be shared on confirmation.")


# Registry. A future gateway provider (Apple Pay / Thawani / Stripe) plugs in here.
PROVIDERS: dict[str, PaymentProvider] = {
    CashProvider.method: CashProvider(),
    BankTransferProvider.method: BankTransferProvider(),
}


def manual_method_choices():
    """(value, label) pairs for the manual methods offered at checkout."""
    return [(m, PROVIDERS[m].label()) for m in PROVIDERS]


def get_provider(method: str) -> PaymentProvider:
    return PROVIDERS[method]
