"""Webové pohledy uživatelského účtu."""

from django.contrib import messages
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import (
    password_validators_help_texts,
)
from django.contrib.auth.views import PasswordChangeView
from django.urls import reverse_lazy


class StemmaPasswordChangeForm(PasswordChangeForm):
    """Nápověda jako prostý text; výchozí seznam nejde vložit do odstavce."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].help_text = " ".join(
            str(text) for text in password_validators_help_texts()
        )


class StemmaPasswordChangeView(PasswordChangeView):
    """Změna vlastního hesla; nepřihlášeného pošle na přihlášení."""

    form_class = StemmaPasswordChangeForm
    template_name = "registration/password_change.html"
    success_url = reverse_lazy("common:overview")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Heslo bylo změněno.")
        return response
