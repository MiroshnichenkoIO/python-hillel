from decimal import Decimal
from typing import Iterator

from django.conf import settings
from django.http import HttpRequest

from catalog.models import Product


class Cart:
    """Cart in session: {product_id: quantity}"""

    def __init__(self, request: HttpRequest) -> None:
        """Initialise the cart"""
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.items: dict[str, int] = cart

    def _save(self) -> None:
        self.session.modified = True

    def add(self, product: Product, quantity: int = 1) -> None:
        key = str(product.pk)
        new_quantity = self.items.get(key, 0) + quantity
        self.items[key] = min(new_quantity, product.stock)
        self._save()

    def remove(self, product: Product) -> None:
        self.items.pop(str(product.pk), None)
        self._save()

    def clear(self) -> None:
        self.items.clear()
        self._save()

    def __iter__(self) -> Iterator[dict]:
        products = Product.objects.in_bulk(int(pk) for pk in self.items)
        for key, quantity in self.items.items():
            product = products.get(int(key))
            if product is not None:
                yield {'product': product, 'quantity': quantity, 'subtotal': product.price * quantity}

    def __len__(self) -> int:
        return sum(self.items.values())

    def total(self) -> Decimal:
        return sum((row['subtotal'] for row in self), Decimal('0'))
