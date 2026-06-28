"""Forms for core (dashboard settings)."""

from django import forms

from .models import SiteSettings

_INPUT = (
    "mt-1 w-full rounded-lg border border-stone-300 px-3 py-2 "
    "focus:border-brand-500 focus:ring-brand-500"
)


class SiteSettingsForm(forms.ModelForm):
    """Edit the SiteSettings singleton from the staff dashboard."""

    class Meta:
        model = SiteSettings
        fields = [
            "price_period",
            "price_full_day",
            "deposit_amount",
            "hold_minutes",
            "whatsapp_number",
            "contact_phone",
            "contact_email",
            "instagram_url",
            "tiktok_url",
            "bank_details",
        ]
        widgets = {"bank_details": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} {_INPUT}".strip()
