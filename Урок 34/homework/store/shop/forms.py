from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Product
from .services import set_price, set_stock


class ProductForm(forms.ModelForm):
    """Товар."""

    price = forms.DecimalField(
        label=_("ціна"),
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
    )
    stock = forms.DecimalField(
        label=_("залишок"),
        min_value=0,
        max_digits=12,
        decimal_places=3,
        initial=0,
    )

    class Meta:
        model = Product
        fields = [
            "name",
            "brand",
            "category",
            "sku",
            "unit",
            "vat_rate",
            "image",
            "image_url",
            "description",
        ]

    def __init__(self, *args, **kwargs) -> None:
        """Поточні значення."""
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["price"] = self.instance.price
            self.initial["stock"] = self.instance.stock

    def save(self, commit: bool = True) -> Product:
        """Зберегти."""
        product = super().save(commit)
        set_price(product, self.cleaned_data["price"])
        set_stock(product, self.cleaned_data["stock"])
        return product
