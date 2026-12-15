from django import forms
from django.utils.translation import gettext_lazy as _

from shop.models import Warehouse

from .models import Order


def check_delivery(data: dict) -> dict[str, str]:
    """Кур'єру потрібні адреса й оплата."""
    if data.get("pickup"):
        return {}
    errors = {
        name: _("Вкажіть для доставки")
        for name in ("city", "address")
        if not data.get(name)
    }
    if data.get("payment") == Order.Payment.CASH:
        errors["payment"] = _(
            "Кур'єр везе лише оплачене. Готівкою можна заплатити в магазині"
        )
    return errors


class OrderCreateForm(forms.ModelForm):
    """Оформлення."""

    pickup = forms.ModelChoiceField(
        Warehouse.objects.pickup(),
        label=_("Отримання"),
        required=False,
        empty_label=_("Доставка кур'єром"),
    )

    class Meta:
        model = Order
        fields = [
            "first_name",
            "last_name",
            "email",
            "pickup",
            "payment",
            "city",
            "address",
        ]
        labels = {
            "first_name": _("Ім'я"),
            "last_name": _("Прізвище"),
            "email": "Email",
            "payment": _("Оплата"),
            "city": _("Місто"),
            "address": _("Адреса"),
        }

    def clean(self) -> dict:
        """Адреса або магазин."""
        data = super().clean()
        if "pickup" not in self.errors:
            for name, message in check_delivery(data).items():
                if name not in self.errors:
                    self.add_error(name, message)
        return data
