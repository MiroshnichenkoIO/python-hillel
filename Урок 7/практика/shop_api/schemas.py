"""Схеми даних магазину: окремо на вхід, окремо на вихід."""

from pydantic import BaseModel, Field


class ProductIn(BaseModel):
    """Товар, який створює адміністратор."""

    title: str = Field(min_length=1, max_length=120)
    price: float = Field(gt=0)
    stock: int = Field(ge=0, default=0)


class Product(ProductIn):
    """Товар, який бачить клієнт."""

    id: int


class OrderIn(BaseModel):
    """Замовлення: що і скільки."""

    product_id: int = Field(ge=1)
    quantity: int = Field(ge=1, le=50)


class Order(OrderIn):
    """Замовлення з розрахованою сумою."""

    id: int
    total: float
