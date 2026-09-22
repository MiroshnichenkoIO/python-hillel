"""Задача 2."""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "DjangoProject2.settings")
django.setup()

from django.db import connection  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from my_app.managers import InsufficientStock  # noqa: E402
from my_app.models import Product, Warehouse, WarehouseStock  # noqa: E402

warehouse = Warehouse.objects.get(name="Центральний")
product = Product.objects.get(sku="SKU-002")
stock = WarehouseStock.objects.get(warehouse=warehouse, product=product)
start = stock.reserved_quantity
print(f"до: quantity={stock.quantity}, reserved={start}, вільно={stock.available}")

with CaptureQueriesContext(connection) as ctx:
    stock = WarehouseStock.objects.reserve(warehouse.pk, product.pk, 3)
print(f"резерв 3: reserved={stock.reserved_quantity}, вільно={stock.available}")
for query in ctx.captured_queries:
    print("  ", query["sql"][:90])

try:
    WarehouseStock.objects.reserve(warehouse.pk, product.pk, 100)
except InsufficientStock as err:
    print("резерв 100:", err)

stock.reserved_quantity = start
stock.save(update_fields=["reserved_quantity"])
print(f"після відкату: reserved={stock.reserved_quantity}")
