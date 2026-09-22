"""Віджети."""
from typing import Any

from django import forms


class SkuInput(forms.TextInput):
    """Артикул."""

    def __init__(self, attrs: dict | None = None) -> None:
        defaults = {
            "class": "sku-input",
            "placeholder": "SKU-001",
            "pattern": "SKU-[0-9]{3}",
            "autocomplete": "off",
        }
        if attrs:
            defaults.update(attrs)
        super().__init__(defaults)

    def format_value(self, value: Any) -> str | None:
        """Показ."""
        if value is None:
            return None
        return str(value).upper()


class PriceInput(forms.NumberInput):
    """Ціна."""

    def __init__(self, attrs: dict | None = None) -> None:
        defaults = {"class": "price-input", "step": "0.01", "min": "0"}
        if attrs:
            defaults.update(attrs)
        super().__init__(defaults)


class DateInput(forms.DateInput):
    """Дата."""

    input_type = "date"


class BootstrapFormMixin:
    """Стилі."""

    css_class = "form-control"
    check_class = "form-check-input"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput, forms.RadioSelect)):
                css = self.check_class
            else:
                css = self.css_class
            existing = widget.attrs.get("class", "")
            widget.attrs["class"] = f"{existing} {css}".strip()
