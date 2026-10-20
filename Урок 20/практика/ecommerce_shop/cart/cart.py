from decimal import Decimal
from typing import Iterator

from catalog.models import Product

CART_SESSION_KEY = 'cart'


class Cart:
    """Cart in session: {product_id: quantity}"""

    def __init__(self, session) -> None:
        self.session = session
        self.items: dict[str, int] = session.setdefault(CART_SESSION_KEY, {})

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
