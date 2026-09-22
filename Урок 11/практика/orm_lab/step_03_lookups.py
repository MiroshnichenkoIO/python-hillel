"""Крок 3. Lookups, Q, F, values/values_list — мова умов Django ORM.

Запуск: python step_03_lookups.py
"""
import datetime
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db.models import F, Q  # noqa: E402

from library.models import Author, Book  # noqa: E402


def titles(qs) -> list:
    """Коротко: лише назви книг."""
    return list(qs.values_list("title", flat=True))


print("=== 1. Порівняння: __gt __gte __lt __lte ===")
print("  price > 500 :", titles(Book.objects.filter(price__gt=500)))
print("  price <= 380:", titles(Book.objects.filter(price__lte=380)))

print("\n=== 2. Рядки: __contains __icontains __startswith ===")
print("  title__icontains='на':", titles(Book.objects.filter(title__icontains="на")))
print("  slug__startswith='ho':", titles(Book.objects.filter(slug__startswith="ho")))

print("\n=== 3. Списки й діапазони: __in __range __isnull ===")
print("  genre__in:", titles(Book.objects.filter(genre__in=["DET", "SCI"])))
print("  price__range(400, 600):", titles(Book.objects.filter(price__range=(400, 600))))
print("  published__isnull=True:", titles(Book.objects.filter(published__isnull=True)))

print("\n=== 4. Дати: __year __month __gte ===")
print("  published__year=1937:", titles(Book.objects.filter(published__year=1937)))
print(
    "  після 1950:",
    titles(Book.objects.filter(published__gte=datetime.date(1950, 1, 1))),
)

print("\n=== 5. Перехід по зв'язку через __ ===")
print(
    "  publisher__name='Фоліо':",
    titles(Book.objects.filter(publisher__name="Фоліо")),
)
print(
    "  authors__name__icontains='толкін':",
    titles(Book.objects.filter(authors__name__icontains="толкін")),
    "  <- ПОРОЖНЬО!",
)
print(
    "  authors__name__contains='Толкін':",
    titles(Book.objects.filter(authors__name__contains="Толкін")),
)
print("  (пастка SQLite: LIKE ігнорує регістр лише для латиниці)")
print(
    "  автори книг видавництва КСД:",
    list(
        Author.objects.filter(books__publisher__name="КСД")
        .distinct()
        .values_list("name", flat=True)
    ),
)

print("\n=== 6. exclude — це NOT ===")
print("  не детективи:", titles(Book.objects.exclude(genre="DET")))

print("\n=== 7. Кілька filter проти одного: різниця на M:N ===")
# Шукаємо книги, де Морозов є саме ПЕРЕКЛАДАЧЕМ.
one_filter = Book.objects.filter(
    authorship__role="TR", authorship__author__name__contains="Морозов"
)
# А тут: є участь із роллю TR І є участь Морозова — можливо, різні участі.
two_filters = Book.objects.filter(authorship__role="TR").filter(
    authorship__author__name__contains="Стругацький"
)
print("  один filter (Морозов І перекладач — одна участь):", titles(one_filter))
print(
    "  два filter (є перекладач І є Стругацький — різні участі):",
    titles(two_filters.distinct()),
)
print(
    "  один filter (Стругацький І перекладач — одна участь):",
    titles(
        Book.objects.filter(
            authorship__role="TR", authorship__author__name__contains="Стругацький"
        )
    ),
)

print("\n=== 8. Q: OR, AND, NOT ===")
cheap_or_scifi = Book.objects.filter(Q(price__lt=400) | Q(genre="SCI"))
print("  дешевші 400 АБО фантастика:", titles(cheap_or_scifi))
print(
    "  фентезі І в наявності:",
    titles(Book.objects.filter(Q(genre="FAN") & Q(stock__gt=0))),
)
print("  НЕ детектив:", titles(Book.objects.filter(~Q(genre="DET"))))

print("\n=== 9. F: порівняння поля з полем і зміна без читання ===")
print(
    "  сторінок більше за ціну:",
    titles(Book.objects.filter(pages__gt=F("price"))),
)
Book.objects.filter(slug="hobbit").update(stock=F("stock") + 5)
print("  stock «Гобіта» після +5:", Book.objects.get(slug="hobbit").stock)
Book.objects.filter(slug="hobbit").update(stock=F("stock") - 5)

print("\n=== 10. values / values_list — словники й кортежі замість об'єктів ===")
print("  values:", list(Book.objects.filter(genre="SCI").values("title", "price")))
print(
    "  values_list:",
    list(Book.objects.filter(genre="SCI").values_list("title", "stock")),
)
print(
    "  flat=True + distinct():",
    list(Book.objects.values_list("genre", flat=True).distinct()),
    "  <- 8 значень, distinct не спрацював!",
)
print(
    "  order_by() скидає Meta.ordering:",
    list(Book.objects.order_by().values_list("genre", flat=True).distinct()),
)
print("  причина — title потрапив у SELECT заради ORDER BY:")
print("   ", Book.objects.values_list("genre", flat=True).distinct().query)

print("\n=== 11. order_by: кілька полів, по зв'язку, випадково ===")
print(
    "  за жанром, потім ціною спадно:",
    titles(Book.objects.order_by("genre", "-price")),
)
print(
    "  за назвою видавництва:",
    list(
        Book.objects.order_by("publisher__name").values_list(
            "publisher__name", "title"
        )
    )[:4],
)
