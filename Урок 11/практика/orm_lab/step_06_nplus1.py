"""Крок 6. N+1 і як його лікувати: select_related, prefetch_related.

Запуск: python step_06_nplus1.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import connection  # noqa: E402
from django.db.models import Prefetch  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from library.models import Author, Book  # noqa: E402

print("=== 1. Хвороба: 1 + N запитів ===")
with CaptureQueriesContext(connection) as ctx:
    for book in Book.objects.all():
        _ = book.publisher.name
print("  книг: 8, запитів:", len(ctx), "(1 на книги + по одному на видавництво)")

print("\n=== 2. Ліки для ForeignKey: select_related — один JOIN ===")
with CaptureQueriesContext(connection) as ctx:
    for book in Book.objects.select_related("publisher"):
        _ = book.publisher.name
print("  запитів:", len(ctx))
print("  JOIN у SQL:", "JOIN" in ctx.captured_queries[0]["sql"])

print("\n=== 3. Для ManyToMany select_related НЕ працює ===")
try:
    list(Book.objects.select_related("authors"))
except Exception as err:
    print(" ", type(err).__name__, ":", str(err)[:120])

print("\n=== 4. Хвороба на M:N ===")
with CaptureQueriesContext(connection) as ctx:
    for book in Book.objects.all():
        _ = [a.name for a in book.authors.all()]
print("  запитів:", len(ctx))

print("\n=== 5. Ліки: prefetch_related — два запити + склейка в Python ===")
with CaptureQueriesContext(connection) as ctx:
    for book in Book.objects.prefetch_related("authors"):
        _ = [a.name for a in book.authors.all()]
print("  запитів:", len(ctx))
for query in ctx.captured_queries:
    print("   -", query["sql"][:80])

print("\n=== 6. Разом: FK і M:N в одному ланцюжку ===")
with CaptureQueriesContext(connection) as ctx:
    for book in Book.objects.select_related("publisher").prefetch_related("authors"):
        _ = book.publisher.name, [a.name for a in book.authors.all()]
print("  запитів:", len(ctx), "— замість 1 + 8 + 8 = 17")

print("\n=== 7. Пастка: filter після prefetch скидає кеш ===")
with CaptureQueriesContext(connection) as ctx:
    for book in Book.objects.prefetch_related("authors")[:3]:
        _ = [a.name for a in book.authors.filter(birth_year__gt=1900)]
print("  запитів:", len(ctx), "— .filter() на зв'язку йде в базу повторно")

print("\n=== 8. Правильно: Prefetch з готовою вибіркою ===")
with CaptureQueriesContext(connection) as ctx:
    prefetch = Prefetch(
        "authors",
        queryset=Author.objects.filter(birth_year__gt=1900),
        to_attr="young_authors",
    )
    for book in Book.objects.prefetch_related(prefetch)[:3]:
        _ = [a.name for a in book.young_authors]
print("  запитів:", len(ctx))

print("\n=== 9. Зворотний бік 1:N теж лікується prefetch_related ===")
with CaptureQueriesContext(connection) as ctx:
    for author in Author.objects.prefetch_related("books"):
        print(f"  {author.name:<22} {[b.title for b in author.books.all()]}")
print("  запитів:", len(ctx))

print("\n=== 10. only / defer: тягнути не всі колонки ===")
with CaptureQueriesContext(connection) as ctx:
    titles = [b.title for b in Book.objects.only("title")]
print("  only('title') SQL:", ctx.captured_queries[0]["sql"][:95])

with CaptureQueriesContext(connection) as ctx:
    book = Book.objects.only("title").first()
    _ = book.description
print("  але звернення до пропущеного поля — ще запит:", len(ctx))

print("\n=== 11. values_list замість об'єктів — найдешевше ===")
with CaptureQueriesContext(connection) as ctx:
    pairs = list(Book.objects.values_list("title", "publisher__name"))
print("  запитів:", len(ctx), "| перші два:", pairs[:2])
