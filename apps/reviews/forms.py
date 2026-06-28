"""Review form."""

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Review


class ReviewForm(forms.ModelForm):
    """Rating (1–5) + optional comment. Rating is set via an Alpine star picker."""

    class Meta:
        model = Review
        fields = ["rating", "comment"]
        widgets = {
            "comment": forms.Textarea(
                attrs={
                    "rows": 4,
                    "class": "mt-1 w-full rounded-lg border border-stone-300 px-3 py-2 "
                    "focus:border-brand-500 focus:ring-brand-500",
                    "placeholder": _("Tell others about your stay…"),
                }
            ),
        }

    def clean_rating(self):
        rating = self.cleaned_data["rating"]
        if not 1 <= rating <= 5:
            raise forms.ValidationError(_("Please give a rating from 1 to 5 stars."))
        return rating
