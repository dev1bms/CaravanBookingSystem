"""Money formatting helpers (registered as a template builtin)."""

from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def omr(value):
    """Format a value as OMR: exactly 3 decimals with a period separator.

    Always unlocalised so that, under the Arabic locale, ``20.000`` does not
    render as ``20,000`` (which reads as twenty *thousand* rial). OMR uses 3
    decimal places (1 rial = 1000 baisa).
    """
    try:
        return f"{Decimal(value):.3f}"
    except (InvalidOperation, TypeError, ValueError):
        return value
