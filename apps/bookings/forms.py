"""Forms for the booking flow."""

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import BookingType, Period
from .payments import manual_method_choices

# A single radio group covering both "full day" and the three single periods.
FULL_DAY = "FULL_DAY"
SELECTION_CHOICES = [
    (Period.P1.value, Period.P1.label),
    (Period.P2.value, Period.P2.label),
    (Period.P3.value, Period.P3.label),
    (FULL_DAY, _("Full day (all periods)")),
]


class BookingForm(forms.Form):
    """Flow B booking form: date + a single time-slot selection + contact."""

    date = forms.DateField(
        label=_("Date"),
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    selection = forms.ChoiceField(
        label=_("Time slot"),
        choices=SELECTION_CHOICES,
        widget=forms.RadioSelect,
    )
    customer_name = forms.CharField(label=_("Full name"), max_length=120)
    customer_phone = forms.CharField(label=_("Phone / WhatsApp"), max_length=20)

    def clean_date(self):
        chosen = self.cleaned_data["date"]
        if chosen < timezone.localdate():
            raise forms.ValidationError(_("Please choose today or a future date."))
        return chosen

    @property
    def booking_type_and_period(self) -> tuple[str, str | None]:
        """Translate the radio selection into (booking_type, period)."""
        selection = self.cleaned_data["selection"]
        if selection == FULL_DAY:
            return BookingType.FULL_DAY, None
        return BookingType.PERIOD, selection


class PaymentForm(forms.Form):
    """Choose a manual payment method (cash / bank transfer)."""

    payment_method = forms.ChoiceField(
        label=_("Payment method"),
        choices=manual_method_choices,
        widget=forms.RadioSelect,
    )
