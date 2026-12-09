"""Пакет магазину: збирає публічний інтерфейс в одному місці."""

from shop.cart import Cart
from shop.products import Product

__all__ = ["Cart", "Product"]

VERSION = "1.0"
