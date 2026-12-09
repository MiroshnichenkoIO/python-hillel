"""Маршрути товарів. APIRouter грає ту саму роль, що Blueprint у Flask."""

from fastapi import APIRouter, HTTPException, status

from .. import storage
from ..schemas import Product, ProductIn

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[Product])
def list_products(in_stock: bool = False) -> list[Product]:
    """Усі товари або лише ті, що є в наявності."""
    items = list(storage.products.values())
    if in_stock:
        items = [item for item in items if item.stock > 0]
    return items


@router.get("/{product_id}", response_model=Product)
def get_product(product_id: int) -> Product:
    """Один товар або 404."""
    product = storage.products.get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")
    return product


@router.post("", response_model=Product, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductIn) -> Product:
    """Додає товар до сховища."""
    product = Product(id=storage.new_product_id(), **payload.model_dump())
    storage.products[product.id] = product
    return product
