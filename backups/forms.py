from django import forms
from django.core.exceptions import ValidationError


class DownloadBackupForm(forms.Form):
    """Záloha obsahuje úplně všechno, proto se heslo zadává znovu."""

    password = forms.CharField(
        label="Vaše heslo",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password"}
        ),
    )

    def __init__(self, *args, user, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._user = user

    def clean_password(self) -> str:
        password = self.cleaned_data["password"]
        if not self._user.check_password(password):
            raise ValidationError("Heslo není správné.", code="invalid")
        return password
