"""Задача 1."""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "DjangoProject2.settings")
django.setup()

from my_app.queries import products_to_watch  # noqa: E402

for product in products_to_watch():
    print(f"{product.sku} {product.title}: вільно {product.free_total}, "
          f"ціна {product.base_price}")
