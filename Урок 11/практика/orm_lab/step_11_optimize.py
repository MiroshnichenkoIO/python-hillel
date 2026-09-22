"""Крок 11. Оптимізація запитів: менше запитів, менше даних, менше роботи.

Кожен пункт — з лічильником запитів або планом виконання.
Запуск: python step_11_optimize.py
"""
import os
import time

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import connection, transaction  # noqa: E402
from django.db.models import Count, F, Prefetch  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from library.models import Author, Book, Publisher  # noqa: E402


def count_queries(label: str, func) -> None:
    """Виконує func і друкує, скільки запитів і часу це коштувало."""
    start = time.perf_counter()
    with CaptureQueriesContext(connection) as ctx:
        result = func()
    spent = (time.perf_counter() - start) * 1000
    print(f"  {label:<44} запитів: {len(ctx):>3} | {spent:6.1f} мс")
    return result


print("=== 1. Правило №1: не ходити в базу в циклі ===")
count_queries("погано: book.publisher.name у циклі",
              lambda: [b.publisher.name for b in Book.objects.all() if b.publisher])
count_queries("добре: select_related('publisher')",
              lambda: [b.publisher.name for b in
                       Book.objects.select_related("publisher") if b.publisher])

print("\n=== 2. Для M:N і зворотного 1:N — prefetch_related ===")
count_queries("погано: book.authors.all() у циклі",
              lambda: [[a.name for a in b.authors.all()] for b in Book.objects.all()])
count_queries("добре: prefetch_related('authors')",
              lambda: [[a.name for a in b.authors.all()]
                       for b in Book.objects.prefetch_related("authors")])

print("\n=== 3. Не рахувати в Python те, що вміє база ===")
count_queries("погано: len(qs) — тягне всі рядки й поля",
              lambda: len(Book.objects.all()))
count_queries("добре: qs.count() — SELECT COUNT(*)",
              lambda: Book.objects.count())
count_queries("погано: if list(qs) — чи є хоч один",
              lambda: bool(list(Book.objects.filter(stock=0))))
count_queries("добре: qs.exists() — LIMIT 1",
              lambda: Book.objects.filter(stock=0).exists())

print("\n  ВАЖЛИВО: якщо рядки все одно потрібні — len(qs) ДЕШЕВШЕ за count(),")
print("  бо count() це ЗАЙВИЙ запит поверх того, що ти й так виконаєш.")

print("\n=== 4. Не тягнути зайві колонки ===")
with CaptureQueriesContext(connection) as ctx:
    list(Book.objects.all())
print("  all()        :", len(ctx.captured_queries[0]["sql"]), "символів SQL")
with CaptureQueriesContext(connection) as ctx:
    list(Book.objects.only("title"))
print("  only('title'):", len(ctx.captured_queries[0]["sql"]), "символів SQL")
with CaptureQueriesContext(connection) as ctx:
    list(Book.objects.values_list("title", flat=True))
print("  values_list  :", len(ctx.captured_queries[0]["sql"]), "символів SQL")
print("  ^ на 8 рядках різниці не відчути, на 100 000 — відчутно")

print("\n=== 5. Запис пакетом, а не по одному ===")
with transaction.atomic():
    count_queries("погано: 20 × Book.objects.create()", lambda: [
        Book.objects.create(title=f"Т{i}", slug=f"t-{i}", price=100)
        for i in range(20)
    ])
    Book.objects.filter(slug__startswith="t-").delete()

    count_queries("добре: bulk_create зі списку", lambda: Book.objects.bulk_create([
        Book(title=f"Т{i}", slug=f"t-{i}", price=100) for i in range(20)
    ]))

print("\n=== 6. Оновлення пакетом ===")
count_queries("погано: цикл obj.save()", lambda: [
    (setattr(b, "stock", b.stock + 1), b.save())
    for b in Book.objects.filter(slug__startswith="t-")
])
count_queries("добре: один update(F('stock') + 1)",
              lambda: Book.objects.filter(slug__startswith="t-")
              .update(stock=F("stock") + 1))

Book.objects.filter(slug__startswith="t-").delete()

print("\n=== 7. in_bulk — словник {pk: об'єкт} одним запитом ===")
ids = list(Book.objects.values_list("pk", flat=True)[:3])
count_queries("погано: get() у циклі",
              lambda: [Book.objects.get(pk=pk) for pk in ids])
count_queries("добре: in_bulk(ids)", lambda: Book.objects.in_bulk(ids))

print("\n=== 8. iterator() — не тримати все в пам'яті ===")
with CaptureQueriesContext(connection) as ctx:
    total = sum(1 for _ in Book.objects.iterator(chunk_size=100))
print(f"  iterator(): {total} книг, запитів: {len(ctx)}")
print("  ^ не кешує результат: другий прохід піде в базу знову,")
print("    зате не тримає 100 000 об'єктів у пам'яті одночасно")

print("\n=== 9. План виконання: чи використовується індекс ===")
indexed = Book.objects.filter(genre="FAN", price__gt=400)
print("  filter(genre, price) — є складений індекс book_genre_price_idx:")
print("   ", indexed.explain())

not_indexed = Book.objects.filter(description__contains="Опис")
print("  filter(description) — індексу немає:")
print("   ", not_indexed.explain())

print("\n=== 10. Індекс на зовнішній ключ Django робить сам ===")
with connection.cursor() as cur:
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='index' "
        "AND tbl_name='library_book'"
    )
    for row in cur.fetchall():
        print("   ", row[0])

print("\n=== 11. Підсумок на реальному сценарії ===")
print("  Задача: показати всі книги з видавництвом, авторами і числом авторів")


def naive():
    """Як пишуть спочатку."""
    data = []
    for book in Book.objects.all():
        data.append({
            "title": book.title,
            "publisher": book.publisher.name if book.publisher else "-",
            "authors": [a.name for a in book.authors.all()],
            "n": book.authors.count(),
        })
    return data


def optimized():
    """Те саме, але за два запити.

    order_by('title') тут ОБОВ'ЯЗКОВИЙ: annotate() скидає Meta.ordering.
    """
    qs = (
        Book.objects.select_related("publisher")
        .prefetch_related(Prefetch("authors", queryset=Author.objects.only("name")))
        .annotate(n=Count("authors"))
        .order_by("title")
    )
    return [{
        "title": book.title,
        "publisher": book.publisher.name if book.publisher else "-",
        "authors": [a.name for a in book.authors.all()],
        "n": book.n,
    } for book in qs]


naive_result = count_queries("наївно", naive)
opt_result = count_queries("оптимізовано", optimized)
print("  результати однакові:",
      [d["title"] for d in naive_result] == [d["title"] for d in opt_result])

print("\n=== 11a. ПАСТКА: annotate() скидає Meta.ordering ===")
print("  Meta.ordering моделі:", Book._meta.ordering)
print("  ORDER BY у all()      :", "ORDER BY" in str(Book.objects.all().query))
print("  ORDER BY у annotate() :",
      "ORDER BY" in str(Book.objects.annotate(n=Count("authors")).query))
print("  ^ порядок рядків стає довільним — БЕЗ жодного попередження.")
print("  Лікування: завжди дописувати .order_by(...) після annotate().")

print("\n=== 12. Як шукати вузькі місця ===")
print("  connection.queries[-1]         — останній SQL (при DEBUG=True)")
print("  CaptureQueriesContext          — порахувати запити в блоці")
print("  qs.explain()                   — план виконання")
print("  django-debug-toolbar           — панель у браузері зі списком запитів")
print("  assertNumQueries(N)            — зафіксувати число запитів у тесті")
