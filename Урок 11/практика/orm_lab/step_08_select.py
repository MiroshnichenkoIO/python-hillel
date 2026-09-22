"""Крок 8. Анатомія SELECT: кожна частина SQL з уроку 8 — і як її сказати в ORM.

Запуск: python step_08_select.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db.models import Avg, Count, F, Q, Value  # noqa: E402
from django.db.models.functions import Concat, Lower, Upper  # noqa: E402

from library.models import Book, Publisher  # noqa: E402


def sql(label: str, qs) -> None:
    """Друкує назву і згенерований SQL у кілька рядків."""
    text = str(qs.query)
    for keyword in (" FROM ", " WHERE ", " GROUP BY ", " HAVING ", " ORDER BY ",
                    " LEFT OUTER JOIN ", " INNER JOIN ", " LIMIT "):
        text = text.replace(keyword, "\n    " + keyword.strip() + " ")
    print(f"\n--- {label} ---\n    {text}")


print("=== 1. SELECT * — які колонки бере Django ===")
sql("Book.objects.all()", Book.objects.all())
print("  ЗАУВАЖ: перелічені ВСІ колонки явно, зірочки * Django не пише")

print("\n=== 2. SELECT лише потрібних колонок ===")
sql("only('title', 'price')", Book.objects.only("title", "price"))
sql("defer('description')", Book.objects.defer("description", "created_at"))
sql("values('title', 'price')", Book.objects.values("title", "price"))

print("\n=== 3. SELECT DISTINCT ===")
sql("order_by().values('genre').distinct()",
    Book.objects.order_by().values("genre").distinct())

print("\n=== 4. WHERE ===")
sql("filter(genre='FAN', stock__gt=0)",
    Book.objects.filter(genre="FAN", stock__gt=0))
sql("filter(Q(a) | Q(b))",
    Book.objects.filter(Q(price__lt=400) | Q(genre="SCI")))
sql("exclude(genre='DET')", Book.objects.exclude(genre="DET"))

print("\n=== 5. JOIN: Django будує сам за шляхом полів ===")
sql("filter(publisher__name='Фоліо')  -> INNER JOIN",
    Book.objects.filter(publisher__name="Фоліо"))
sql("select_related('publisher')  -> INNER/LEFT JOIN + колонки обох таблиць",
    Book.objects.select_related("publisher"))

print("\n=== 6. GROUP BY + агрегати ===")
sql("values('genre').annotate(n=Count('id'))",
    Book.objects.order_by().values("genre").annotate(n=Count("id")))

print("\n=== 7. HAVING ===")
sql("annotate(n=Count('books')).filter(n__gte=3)",
    Publisher.objects.annotate(n=Count("books")).filter(n__gte=3))

print("\n=== 8. ORDER BY + LIMIT/OFFSET ===")
sql("order_by('-price')[:3]", Book.objects.order_by("-price")[:3])

print("\n=== 9. Обчислювані колонки в SELECT ===")
sql("annotate(value=F('price') * F('stock'))",
    Book.objects.annotate(value=F("price") * F("stock")))
sql("annotate(Upper('title'))", Book.objects.annotate(caps=Upper("title")))
sql("annotate(Concat(title, ' / ', publisher__name))",
    Book.objects.annotate(
        full=Concat("title", Value(" / "), "publisher__name")
    ))

print("\n=== 10. Підзапит: filter(pk__in=...) ===")
inner = Publisher.objects.filter(country="Україна").values("pk")
sql("filter(publisher__in=<підзапит>)", Book.objects.filter(publisher__in=inner))

print("\n=== 11. Що реально повертається ===")
print("  .all()          ->", type(Book.objects.all()[0]).__name__, "(об'єкт моделі)")
print("  .values()       ->", type(Book.objects.values("title")[0]).__name__)
print("  .values_list()  ->", type(Book.objects.values_list("title")[0]).__name__)
print("  .aggregate()    ->", type(Book.objects.aggregate(a=Avg("price"))).__name__)
print("  .annotate()     ->", type(Book.objects.annotate(n=Count("id"))[0]).__name__,
      "(об'єкт + зайве поле n)")

print("\n=== 12. Той самий результат — три різні SELECT ===")
print("  об'єкти  :", [b.title for b in Book.objects.filter(genre="SCI")])
print("  словники :", list(Book.objects.filter(genre="SCI").values("title")))
print("  кортежі  :",
      list(Book.objects.filter(genre="SCI").values_list("title", flat=True)))

print("\n=== 13. get() — це SELECT, який зобов'язаний дати рівно 1 рядок ===")
print("  get(slug='lotr'):", Book.objects.get(slug="lotr"))
try:
    Book.objects.get(slug="немає")
except Book.DoesNotExist:
    print("  get(неіснуючий) -> Book.DoesNotExist")
try:
    Book.objects.get(genre="FAN")
except Book.MultipleObjectsReturned as err:
    print("  get(де 3 рядки) -> MultipleObjectsReturned:", str(err)[:60])
