"""Задача 3."""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "DjangoProject2.settings")
django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection, reset_queries  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402

from my_app.models import Order  # noqa: E402

settings.DEBUG = True
setup_test_environment()

reset_queries()
for order in Order.objects.all():
    order.warehouse.name
    for item in order.items.all():
        item.product.title
print("без оптимізації:", len(connection.queries), "запитів")

reset_queries()
response = Client().get("/orders/")
print("/orders/ ->", response.status_code, "|", len(connection.queries), "запити:")
for query in connection.queries:
    print("  ", " ".join(query["sql"].split())[:100])
