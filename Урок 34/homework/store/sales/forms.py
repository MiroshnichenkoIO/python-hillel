from django import forms
from django.utils.translation import gettext_lazy as _

from shop.models import Warehouse


class WarehouseForm(forms.Form):
    """Склад звіту."""

    warehouse = forms.ModelChoiceField(
        Warehouse.objects.order_by("name"),
        label=_("Склад"),
        empty_label=None,
    )


class PeriodForm(forms.Form):
    """Період звіту."""

    start = forms.DateField(
        label=_("З"),
        widget=forms.DateInput({"type": "date"}, format="%Y-%m-%d"),
    )
    end = forms.DateField(
        label=_("По"),
        widget=forms.DateInput({"type": "date"}, format="%Y-%m-%d"),
    )

    def clean(self) -> dict:
        """Порядок дат."""
        data = super().clean()
        if "start" in data and "end" in data and data["start"] > data["end"]:
            raise forms.ValidationError(_("Початок пізніше за кінець"))
        return data
