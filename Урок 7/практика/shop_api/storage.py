"""Сховище в пам'яті: на уроці 8 його місце займе справжня база."""

from .schemas import Order, Product

products: dict[int, Product] = {
    1: Product(id=1, title="Кобзар", price=250.0, stock=5),
    2: Product(id=2, title="Місто", price=310.0, stock=2),
    3: Product(id=3, title="Тигролови", price=180.0, stock=0),
}

orders: dict[int, Order] = {}

_next_product_id = 4
_next_order_id = 1


def new_product_id() -> int:
    """Видає наступний вільний номер товару."""
    global _next_product_id
    value = _next_product_id
    _next_product_id += 1
    return value


def new_order_id() -> int:
    """Видає наступний вільний номер замовлення."""
    global _next_order_id
    value = _next_order_id
    _next_order_id += 1
    return value
