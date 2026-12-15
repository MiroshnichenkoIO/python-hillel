from copy import deepcopy
from decimal import Decimal
from typing import Iterator

from django.conf import settings
from django.http import HttpRequest

from shop.models import Product


class Cart:
    """Кошик."""

    def __init__(self, request: HttpRequest) -> None:
        """Кошик із сесії."""
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart

    def add(
        self,
        product: Product,
        quantity: int = 1,
        override_quantity: bool = False,
    ) -> None:
        """Додати товар."""
        product_id = str(product.id)
        if product_id not in self.cart:
            self.cart[product_id] = {"quantity": 0}
        if override_quantity:
            self.cart[product_id]["quantity"] = quantity
        else:
            self.cart[product_id]["quantity"] += quantity
        self.cart[product_id]["quantity"] = min(
            self.cart[product_id]["quantity"], int(product.stock)
        )
        if self.cart[product_id]["quantity"] < 1:
            del self.cart[product_id]
        self.save()

    def remove(self, product: Product) -> None:
        """Прибрати товар."""
        self.cart.pop(str(product.id), None)
        self.save()

    def clear(self) -> None:
        """Очистити."""
        del self.session[settings.CART_SESSION_ID]
        self.save()

    def save(self) -> None:
        """Зберегти."""
        self.session.modified = True

    def __iter__(self) -> Iterator[dict]:
        """Рядки кошика."""
        products = Product.objects.online().filter(id__in=self.cart.keys())
        cart = deepcopy(self.cart)
        for product in products:
            cart[str(product.id)]["product"] = product
        for item in cart.values():
            if "product" not in item or item["quantity"] < 1:
                continue
            item["price"] = item["product"].price
            item["total_price"] = item["price"] * item["quantity"]
            yield item

    def __len__(self) -> int:
        """Кількість."""
        return sum(item["quantity"] for item in self.cart.values())

    def get_total_price(self) -> Decimal:
        """Сума."""
        return sum((item["total_price"] for item in self), Decimal("0"))
