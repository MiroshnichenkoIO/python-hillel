from django import forms
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _

from .models import CustomUser


class SignUpForm(forms.ModelForm):
    """Реєстрація."""

    password = forms.CharField(
        label=_("Пароль"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=_("Не менше 8 символів, не лише цифри"),
    )
    password2 = forms.CharField(
        label=_("Повторіть пароль"),
        strip=False,
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=_("Необов'язково"),
    )

    class Meta:
        model = CustomUser
        fields = ("username", "email", "phone")
        labels = {"username": _("Логін")}
        help_texts = {
            "username": "",
            "email": _("Необов'язково"),
            "phone": _("Необов'язково"),
        }
        widgets = {
            "username": forms.TextInput(
                attrs={"autocomplete": "username", "autofocus": True}
            ),
        }

    def clean_password(self) -> str:
        """Пароль."""
        password = self.cleaned_data["password"]
        user = CustomUser(username=self.cleaned_data.get("username", ""))
        validate_password(password, user)
        return password

    def clean(self) -> dict:
        """Повтор пароля."""
        cleaned = super().clean()
        password2 = cleaned.get("password2")
        if password2 and password2 != cleaned.get("password"):
            self.add_error("password2", _("Паролі не збігаються"))
        return cleaned

    def save(self, commit: bool = True) -> CustomUser:
        """Зберегти."""
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user
