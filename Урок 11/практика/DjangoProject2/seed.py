"""Тестові дані."""
import os
from decimal import Decimal

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "DjangoProject2.settings")
django.setup()

from my_app.models import (  # noqa: E402
    Order,
    OrderItem,
    Product,
    Warehouse,
    WarehouseStock,
)

WAREHOUSES = [
    ("Центральний", "Київ", True),
    ("Лівобережний", "Київ", True),
    ("Південний", "Одеса", True),
    ("Старий", "Харків", False),
]
for name, city, is_active in WAREHOUSES:
    Warehouse.objects.update_or_create(
        name=name, defaults={"city": city, "is_active": is_active}
    )

PRODUCTS = [
    ("SKU-001", "Зошит", "45.50", True),
    ("SKU-002", "Ноутбук", "32000.00", True),
    ("SKU-003", "Рюкзак", "850.00", True),
    ("SKU-004", "Монітор", "9500.00", True),
    ("SKU-005", "Ручка", "25.00", True),
    ("SKU-006", "Принтер", "7800.00", False),
    ("SKU-007", "Сервер", "150000.00", True),
]
for sku, title, price, is_active in PRODUCTS:
    Product.objects.update_or_create(
        sku=sku,
        defaults={
            "title": title,
            "base_price": Decimal(price),
            "is_active": is_active,
        },
    )

STOCKS = [
    ("Центральний", "SKU-001", 500, 100),
    ("Центральний", "SKU-002", 10, 2),
    ("Центральний", "SKU-003", 5, 4),
    ("Лівобережний", "SKU-003", 2, 0),
    ("Центральний", "SKU-005", 0, 0),
    ("Південний", "SKU-005", 2, 0),
    ("Південний", "SKU-004", 8, 1),
    ("Центральний", "SKU-006", 3, 0),
]
for warehouse_name, sku, quantity, reserved in STOCKS:
    WarehouseStock.objects.update_or_create(
        warehouse=Warehouse.objects.get(name=warehouse_name),
        product=Product.objects.get(sku=sku),
        defaults={"quantity": quantity, "reserved_quantity": reserved},
    )

if not Order.objects.exists():
    central = Warehouse.objects.get(name="Центральний")
    south = Warehouse.objects.get(name="Південний")
    ORDERS = [
        (central, Order.Status.PENDING, [("SKU-001", 20), ("SKU-002", 1)]),
        (central, Order.Status.PROCESSING, [("SKU-003", 3)]),
        (south, Order.Status.SHIPPED, [("SKU-004", 1), ("SKU-005", 2)]),
        (central, Order.Status.CANCELLED, [("SKU-001", 5)]),
    ]
    for warehouse, status, items in ORDERS:
        order = Order.objects.create(warehouse=warehouse, status=status)
        for sku, quantity in items:
            product = Product.objects.get(sku=sku)
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price_at_order=product.base_price,
            )

print(
    "складів:", Warehouse.objects.count(),
    "| товарів:", Product.objects.count(),
    "| залишків:", WarehouseStock.objects.count(),
    "| замовлень:", Order.objects.count(),
)
