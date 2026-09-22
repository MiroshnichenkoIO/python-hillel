"""Крок 7. Запис: save, create, update, bulk_create, get_or_create, atomic.

Скрипт прибирає за собою — після нього база така сама, як до запуску.
Запуск: python step_07_write.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import IntegrityError, connection, transaction  # noqa: E402
from django.db.models import F  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from library.models import Book, Publisher  # noqa: E402

folio = Publisher.objects.get(name="Фоліо")
print("книг на старті:", Book.objects.count())

print("\n=== 1. save() проти create() ===")
with CaptureQueriesContext(connection) as ctx:
    book = Book(title="Тест 1", slug="test-1", price=100, publisher=folio)
    book.save()
print("  save():  запитів =", len(ctx), "| pk =", book.pk)

with CaptureQueriesContext(connection) as ctx:
    book2 = Book.objects.create(title="Тест 2", slug="test-2", price=200)
print("  create():запитів =", len(ctx), "| pk =", book2.pk)

print("\n=== 2. save() вдруге — це UPDATE усіх колонок ===")
book.price = 150
with CaptureQueriesContext(connection) as ctx:
    book.save()
print("  SQL:", ctx.captured_queries[0]["sql"][:90], "...")

print("\n  update_fields — оновити лише потрібне:")
book.price = 170
with CaptureQueriesContext(connection) as ctx:
    book.save(update_fields=["price"])
print("  SQL:", ctx.captured_queries[0]["sql"])

print("\n=== 3. QuerySet.update() — один UPDATE на всі рядки ===")
with CaptureQueriesContext(connection) as ctx:
    changed = Book.objects.filter(slug__startswith="test-").update(stock=10)
print("  оновлено рядків:", changed, "| запитів:", len(ctx))
print("  ВАЖЛИВО: update() не викликає save(), тож auto_now не спрацює")

print("\n=== 4. F() — рахує база, без гонки ===")
with CaptureQueriesContext(connection) as ctx:
    Book.objects.filter(slug="test-1").update(stock=F("stock") + 3)
print("  SQL:", ctx.captured_queries[0]["sql"])
print("  stock:", Book.objects.get(slug="test-1").stock)

print("\n=== 5. bulk_create — один INSERT замість N ===")
batch = [
    Book(title=f"Пакет {i}", slug=f"bulk-{i}", price=100 + i) for i in range(5)
]
with CaptureQueriesContext(connection) as ctx:
    Book.objects.bulk_create(batch)
print("  створено 5 книг, запитів:", len(ctx))
print("  pk присвоєні:", [b.pk for b in batch])

print("\n=== 6. get_or_create / update_or_create ===")
obj, created = Book.objects.get_or_create(
    slug="test-1", defaults={"title": "Не створиться", "price": 999}
)
print("  get_or_create існуючої:", obj.title, "| created =", created)

obj, created = Book.objects.get_or_create(
    slug="test-3", defaults={"title": "Тест 3", "price": 300}
)
print("  get_or_create нової   :", obj.title, "| created =", created)

obj, created = Book.objects.update_or_create(
    slug="test-3", defaults={"title": "Тест 3 оновлений", "price": 333}
)
print("  update_or_create      :", obj.title, obj.price, "| created =", created)

print("\n=== 7. Транзакція: або все, або нічого ===")
before = Book.objects.count()
try:
    with transaction.atomic():
        Book.objects.create(title="У транзакції", slug="tx-ok", price=50)
        Book.objects.create(title="Погана ціна", slug="tx-bad", price=0)
except IntegrityError as err:
    print("  впало:", str(err)[:60])
print("  книг до:", before, "| після:", Book.objects.count(), "— відкотилось усе")

print("\n=== 8. delete() повертає, що саме видалено ===")
result = Book.objects.filter(slug__startswith="test-").delete()
print("  видалено:", result)
result = Book.objects.filter(slug__startswith="bulk-").delete()
print("  видалено:", result)

print("\nкниг у кінці:", Book.objects.count())
