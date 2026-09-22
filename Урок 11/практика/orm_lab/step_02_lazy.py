"""Крок 2. QuerySet лінивий: коли SQL справді летить у базу.

Запуск: python step_02_lazy.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import connection  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from library.models import Book  # noqa: E402


print("=== 1. Побудова ланцюжка — 0 запитів ===")
with CaptureQueriesContext(connection) as ctx:
    qs = Book.objects.filter(is_active=True).exclude(stock=0).order_by("-price")
    qs = qs.filter(price__lt=700)
print("  запитів після трьох викликів:", len(ctx))
print("  тип qs:", type(qs).__name__)

print("\n=== 2. Ітерація — один запит на весь ланцюжок ===")
with CaptureQueriesContext(connection) as ctx:
    titles = [b.title for b in qs]
print("  запитів:", len(ctx))
print("  SQL:", ctx.captured_queries[0]["sql"])
print("  результат:", titles)

print("\n=== 3. Кеш QuerySet: другий прохід — 0 запитів ===")
with CaptureQueriesContext(connection) as ctx:
    again = [b.title for b in qs]
    total = len(qs)
print("  запитів:", len(ctx), "| len(qs) =", total)

print("\n=== 4. А ось це — щоразу новий запит ===")
with CaptureQueriesContext(connection) as ctx:
    Book.objects.count()
    Book.objects.filter(stock=0).exists()
    Book.objects.first()
print("  запитів:", len(ctx))
for query in ctx.captured_queries:
    print("   -", query["sql"][:95])

print("\n=== 5. count() проти len(): різний SQL ===")
with CaptureQueriesContext(connection) as ctx:
    Book.objects.all().count()
print("  count() :", ctx.captured_queries[0]["sql"])
with CaptureQueriesContext(connection) as ctx:
    len(Book.objects.all())
print("  len()   :", ctx.captured_queries[0]["sql"][:95], "... (тягне всі поля)")

print("\n=== 6. Зріз стає LIMIT/OFFSET ===")
with CaptureQueriesContext(connection) as ctx:
    list(Book.objects.order_by("price")[2:5])
print("  SQL:", ctx.captured_queries[0]["sql"])

print("\n=== 7. Власні методи менеджера ланцюжаться ===")
with CaptureQueriesContext(connection) as ctx:
    cheap = list(Book.objects.active().in_stock().cheaper_than(500))
print("  запитів:", len(ctx))
print("  книги:", [b.title for b in cheap])
print("  SQL:", ctx.captured_queries[0]["sql"])

print("\n=== 8. Пастка: два однакові виклики — два запити ===")
with CaptureQueriesContext(connection) as ctx:
    first = list(Book.objects.filter(genre=Book.Genre.SCIFI))
    second = list(Book.objects.filter(genre=Book.Genre.SCIFI))
print("  запитів:", len(ctx), "— кеш живе в об'єкті QuerySet, а не глобально")
