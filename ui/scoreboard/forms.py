from django import forms


ROLE_CHOICES = (
    ("administrator", "Administrator"),
    ("referee", "Referee"),
    ("viewer", "Viewer"),
)


class LoginForm(forms.Form):
    username = forms.CharField(max_length=64)
    password = forms.CharField(widget=forms.PasswordInput, max_length=256)


class CreateAccountForm(forms.Form):
    username = forms.RegexField(
        regex=r"^[a-zA-Z0-9_.-]{3,64}$",
        max_length=64,
        help_text="Use 3-64 letters, numbers, periods, underscores, or hyphens.",
    )
    password = forms.CharField(
        min_length=12,
        max_length=256,
        widget=forms.PasswordInput,
        help_text="Use at least 12 characters.",
    )
    role = forms.ChoiceField(choices=ROLE_CHOICES)


class UpdateAccountForm(forms.Form):
    role = forms.ChoiceField(choices=ROLE_CHOICES)
    is_active = forms.BooleanField(required=False, label="Active")
