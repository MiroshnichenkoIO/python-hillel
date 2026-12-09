"""Маршрути замовлень: перевірка залишку і зміна стану сховища."""

from fastapi import APIRouter, HTTPException, status

from .. import storage
from ..schemas import Order, OrderIn

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=list[Order])
def list_orders() -> list[Order]:
    """Усі оформлені замовлення."""
    return list(storage.orders.values())


@router.post("", response_model=Order, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderIn) -> Order:
    """Оформлює замовлення, якщо товару вистачає."""
    product = storage.products.get(payload.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    if product.stock < payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"На складі лише {product.stock} шт.",
        )

    product.stock -= payload.quantity
    order = Order(
        id=storage.new_order_id(),
        total=round(product.price * payload.quantity, 2),
        **payload.model_dump(),
    )
    storage.orders[order.id] = order
    return order
