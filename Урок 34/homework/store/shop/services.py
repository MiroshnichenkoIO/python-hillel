from decimal import Decimal

from django.db import transaction

from .models import Price, PriceType, Product, Stock, Warehouse


class OutOfStockError(Exception):
    """Немає на складі."""


def get_online_warehouse() -> Warehouse:
    """Склад сайту."""
    warehouse = Warehouse.objects.filter(is_online=True).first()
    if warehouse is None:
        price_type = PriceType.objects.create(name="Роздрібна")
        warehouse = Warehouse.objects.create(
            code="online",
            name="Склад сайту",
            price_type=price_type,
            is_online=True,
        )
    return warehouse


@transaction.atomic
def set_online_warehouse(warehouse: Warehouse) -> None:
    """Обрати склад сайту."""
    Warehouse.objects.filter(is_online=True).update(is_online=False)
    warehouse.is_online = True
    warehouse.save(update_fields=["is_online"])


def set_price(product: Product, price: Decimal) -> None:
    """Ціна сайту."""
    Price.objects.update_or_create(
        product=product,
        price_type=get_online_warehouse().price_type,
        defaults={"price": price},
    )


def set_stock(product: Product, quantity: Decimal) -> None:
    """Залишок сайту."""
    Stock.objects.update_or_create(
        product=product,
        warehouse=get_online_warehouse(),
        defaults={"quantity": quantity},
    )


def check_stock(
    product: Product, warehouse: Warehouse, quantity: Decimal
) -> None:
    """Чи вистачає."""
    if not Stock.objects.filter(
        product=product, warehouse=warehouse, quantity__gte=quantity
    ).exists():
        raise OutOfStockError(product.name)


def write_off(
    product: Product,
    warehouse: Warehouse,
    quantity: Decimal,
    allow_minus: bool = False,
) -> None:
    """Списати."""
    if allow_minus:
        Stock.objects.get_or_create(product=product, warehouse=warehouse)
    stock = (
        Stock.objects.select_for_update()
        .filter(product=product, warehouse=warehouse)
        .first()
    )
    if stock is None or (stock.quantity < quantity and not allow_minus):
        raise OutOfStockError(product.name)
    stock.quantity -= quantity
    stock.save(update_fields=["quantity"])


def return_stock(
    product: Product, warehouse: Warehouse, quantity: Decimal
) -> None:
    """Повернути."""
    Stock.objects.get_or_create(product=product, warehouse=warehouse)
    stock = Stock.objects.select_for_update().get(
        product=product, warehouse=warehouse
    )
    stock.quantity += quantity
    stock.save(update_fields=["quantity"])
