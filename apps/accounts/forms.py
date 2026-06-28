"""Account forms (signup, login)."""

from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils.translation import gettext_lazy as _

from .models import User

_INPUT_CLASS = (
    "mt-1 w-full rounded-lg border border-stone-300 px-3 py-2 "
    "focus:border-brand-500 focus:ring-brand-500"
)


class TailwindFormMixin:
    """Apply consistent Tailwind classes to every field widget."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} {_INPUT_CLASS}".strip()


class SignUpForm(TailwindFormMixin, UserCreationForm):
    """Customer registration — phone is required (needed for WhatsApp)."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "phone", "email", "whatsapp")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone"].required = True
        self.fields["first_name"].required = True
        self.fields["first_name"].label = _("Full name")
        self.fields["email"].required = False


class LoginForm(TailwindFormMixin, AuthenticationForm):
    """Styled login form."""
