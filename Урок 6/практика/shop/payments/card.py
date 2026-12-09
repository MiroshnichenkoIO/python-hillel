"""Оплата карткою. Показує відносний імпорт із сусіднього пакета."""

from ..products import Product


def pay(product: Product) -> str:
    """Імітує оплату товару карткою."""
    return f"Оплачено карткою: {product}"
