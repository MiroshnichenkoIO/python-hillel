"""Модуль пакета: кошик, що спирається на сусідній модуль."""

from shop.products import Product


class Cart:
    """Кошик покупок."""

    def __init__(self) -> None:
        """Створює порожній кошик."""
        self.items: list[Product] = []

    def add(self, product: Product) -> None:
        """Додає товар до кошика."""
        self.items.append(product)

    def total(self) -> float:
        """Повертає загальну вартість кошика."""
        return sum(item.price for item in self.items)
