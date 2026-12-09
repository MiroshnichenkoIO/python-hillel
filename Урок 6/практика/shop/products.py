"""Модуль пакета: опис товару."""

from dataclasses import dataclass


@dataclass
class Product:
    """Товар з назвою та ціною."""

    name: str
    price: float

    def __str__(self) -> str:
        """Повертає товар у вигляді рядка."""
        return f"{self.name} — {self.price:.2f} грн"
