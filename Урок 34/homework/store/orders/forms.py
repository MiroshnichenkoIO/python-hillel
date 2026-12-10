from django import forms
from django.utils.translation import gettext_lazy as _

from shop.models import Warehouse

from .models import Order


def check_address(data: dict) -> dict[str, str]:
    """Доставці потрібна адреса."""
    if data.get("pickup"):
        return {}
    return {
        name: _("Вкажіть для доставки")
        for name in ("city", "address")
        if not data.get(name)
    }


class OrderCreateForm(forms.ModelForm):
    """Оформлення."""

    pickup = forms.ModelChoiceField(
        Warehouse.objects.pickup(),
        label=_("Отримання"),
        required=False,
        empty_label=_("Доставка за адресою"),
    )

    class Meta:
        model = Order
        fields = [
            "first_name",
            "last_name",
            "email",
            "pickup",
            "city",
            "address",
        ]
        labels = {
            "first_name": _("Ім'я"),
            "last_name": _("Прізвище"),
            "email": "Email",
            "city": _("Місто"),
            "address": _("Адреса"),
        }

    def clean(self) -> dict:
        """Адреса або магазин."""
        data = super().clean()
        if "pickup" not in self.errors:
            for name, message in check_address(data).items():
                if name not in self.errors:
                    self.add_error(name, message)
        return data
