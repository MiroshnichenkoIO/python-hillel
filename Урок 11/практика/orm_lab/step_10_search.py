"""Крок 10. Пошук через анотації: обчислені поля, за якими можна шукати.

Головна тема — чому на SQLite пошук по кирилиці не працює «з коробки»
і що з цим робити.

Запуск: python step_10_search.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import connection  # noqa: E402
from django.db.backends.signals import connection_created  # noqa: E402
from django.db.models import (  # noqa: E402
    BooleanField,
    Case,
    Count,
    F,
    Q,
    Value,
    When,
)
from django.db.models.functions import Concat, Length, Lower  # noqa: E402
from django.dispatch import receiver  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from library.models import Author, Book  # noqa: E402


def titles(qs) -> list:
    """Лише назви книг."""
    return list(qs.values_list("title", flat=True))


print("=== 1. Чому пошук по кирилиці мовчить ===")
print("  SQLite виконує LOWER/UPPER/LIKE лише для латиниці:")
with connection.cursor() as cur:
    for expr in ["LOWER('Толкін')", "LOWER('Tolkien')",
                 "'Толкін' LIKE '%толкін%'", "'Tolkien' LIKE '%tolkien%'"]:
        cur.execute("SELECT " + expr)
        print(f"    {expr:<28} -> {cur.fetchone()[0]!r}")
print("  Python при цьому вміє:", "Толкін".lower())

print("\n  Наслідок:")
print("    filter(name__icontains='толкін') ->",
      list(Author.objects.filter(name__icontains="толкін")
           .values_list("name", flat=True)))

print("\n=== 2. Лікування: віддати SQLite Python-ську lower() ===")


@receiver(connection_created)
def register_unicode_functions(sender, connection, **kwargs):
    """Підміняє LOWER/UPPER у SQLite на Python-ські (розуміють Unicode).

    У справжньому проєкті це ставлять в `apps.py` -> `AppConfig.ready()`.
    """
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "lower", 1, lambda s: s.lower() if s else s
        )
        connection.connection.create_function(
            "upper", 1, lambda s: s.upper() if s else s
        )


connection.close()  # щоб з'єднання відкрилось наново і сигнал спрацював

query = "толкін"
found = (
    Author.objects.annotate(name_lower=Lower("name"))
    .filter(name_lower__contains=query)
)
print("  annotate(Lower('name')).filter(contains='толкін'):",
      list(found.values_list("name", flat=True)))
print("  SQL:", " ".join(str(found.query).split()).split("WHERE")[1][:70])

print("\n  ВАЖЛИВО: icontains це НЕ лікує —")
print("    filter(name__icontains='толкін') ->",
      list(Author.objects.filter(name__icontains="толкін")
           .values_list("name", flat=True)))
print("    бо Django генерує просто LIKE, без виклику LOWER().")
print("    Працює лише явна анотація Lower() + __contains.")

print("\n=== 3. Пошук по складеному полю ===")
combo = Book.objects.annotate(
    haystack=Lower(Concat("title", Value(" "), "publisher__name"))
)
for needle in ["аба", "нілі", "ксд"]:
    print(f"  '{needle}':", titles(combo.filter(haystack__contains=needle)))

print("\n=== 4. Пошук по кількох полях одразу: Q ===")


def search(text: str):
    """Шукає в назві, описі та імені автора. Порожній запит — усе."""
    if not text.strip():
        return Book.objects.all()
    low = text.lower()
    return (
        Book.objects.annotate(
            t=Lower("title"), d=Lower("description"), a=Lower("authors__name")
        )
        .filter(Q(t__contains=low) | Q(d__contains=low) | Q(a__contains=low))
        .distinct()
    )


for needle in ["крісті", "перснів", "стругацький", "нарнії"]:
    print(f"  '{needle}':", titles(search(needle)))

print("\n=== 5. Анотація-ознака: збіг у назві важливіший за збіг в описі ===")
needle = "нілі"
ranked = (
    Book.objects.annotate(
        t=Lower("title"),
        d=Lower("description"),
        in_title=Case(
            When(t__contains=needle, then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        ),
    )
    .filter(Q(t__contains=needle) | Q(d__contains=needle))
    .order_by("-in_title", "title")
)
for book in ranked:
    print(f"  {book.title:<32} збіг у назві: {book.in_title}")

print("\n=== 6. Пошук за ПІДРАХУНКОМ: книги, де більше одного автора ===")
multi = Book.objects.annotate(n=Count("authors")).filter(n__gt=1)
for book in multi:
    print(f"  {book.title:<24} авторів: {book.n}")
print("  ^ фільтр по анотації став HAVING:", "HAVING" in str(multi.query))

print("\n=== 7. Пошук за обчисленим числом ===")
rich = (
    Book.objects.annotate(value=F("price") * F("stock"))
    .filter(value__gt=2000)
    .order_by("-value")
)
for book in rich:
    print(f"  {book.title:<24} {book.price} × {book.stock} = {book.value}")

print("\n=== 8. Пошук за довжиною рядка ===")
for book in Book.objects.annotate(n=Length("title")).filter(n__gt=20):
    print(f"  {book.title:<32} літер: {book.n}")

print("\n=== 9. Порожній запит ===")
print("  search(''):", len(titles(search(""))), "книг")
print("  ^ порожній рядок входить у будь-який текст, тому у view")
print("    перевіряй: якщо запиту немає — не фільтруй узагалі")

print("\n=== 10. Скільки коштує пошук ===")
with CaptureQueriesContext(connection) as ctx:
    result = titles(search("крісті"))
print("  запитів:", len(ctx), "| знайдено:", len(result), "->", result)

print("\n=== 11. На PostgreSQL усе це не потрібно ===")
print("  icontains працює з кирилицею одразу;")
print("  плюс є SearchVector/SearchQuery/SearchRank (повнотекстовий пошук)")
print("  і TrigramSimilarity (пошук з опечатками) з django.contrib.postgres.")
