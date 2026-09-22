"""Крок 5. aggregate і annotate: підсумки по всій таблиці та по кожному рядку.

Запуск: python step_05_aggregate.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db.models import Avg, Count, F, Max, Min, Q, Sum  # noqa: E402

from library.models import Author, Book, Publisher  # noqa: E402

print("=== 1. aggregate — одне число по всій вибірці (словник) ===")
stats = Book.objects.aggregate(
    total=Count("id"),
    avg_price=Avg("price"),
    max_price=Max("price"),
    min_price=Min("price"),
    on_stock=Sum("stock"),
)
for key, value in stats.items():
    print(f"  {key:<10} = {value}")

print("\n=== 2. aggregate працює після filter ===")
print("  тільки фентезі:", Book.objects.filter(genre="FAN").aggregate(Avg("price")))

print("\n=== 3. annotate — своє число до КОЖНОГО рядка ===")
publishers = Publisher.objects.annotate(
    books_count=Count("books"),
    total_stock=Sum("books__stock"),
    avg_price=Avg("books__price"),
).order_by("-books_count")
for pub in publishers:
    print(
        f"  {pub.name:<22} книг={pub.books_count} "
        f"склад={pub.total_stock} середня={pub.avg_price:.2f}"
    )

print("\n=== 4. SQL під annotate — це GROUP BY ===")
print(" ", Publisher.objects.annotate(n=Count("books")).query)

print("\n=== 5. annotate + filter ПІСЛЯ = HAVING ===")
busy = Publisher.objects.annotate(n=Count("books")).filter(n__gte=3)
print("  видавництва з 3+ книгами:", [p.name for p in busy])
print("  HAVING у SQL:", "HAVING" in str(busy.query))

print("\n=== 6. Порядок має значення: filter ДО annotate = WHERE ===")
before = Publisher.objects.filter(books__stock__gt=0).annotate(n=Count("books"))
after = Publisher.objects.annotate(n=Count("books")).filter(books__stock__gt=0)
print("  filter ДО annotate (рахує лише книги в наявності):")
for pub in before:
    print(f"    {pub.name:<22} n={pub.n}")
print("  annotate ДО filter (рахує всі книги видавництва):")
for pub in after.distinct():
    print(f"    {pub.name:<22} n={pub.n}")

print("\n=== 7. Count з умовою: filter усередині агрегата ===")
genres = Publisher.objects.annotate(
    fantasy=Count("books", filter=Q(books__genre="FAN")),
    detective=Count("books", filter=Q(books__genre="DET")),
)
for pub in genres:
    print(f"  {pub.name:<22} фентезі={pub.fantasy} детективів={pub.detective}")

print("\n=== 8. Count(distinct=True) — пастка подвійного JOIN ===")
wrong = Publisher.objects.annotate(
    n_books=Count("books"), n_authors=Count("books__authors")
)
right = Publisher.objects.annotate(
    n_books=Count("books", distinct=True),
    n_authors=Count("books__authors", distinct=True),
)
print("  без distinct:")
for pub in wrong:
    print(f"    {pub.name:<22} книг={pub.n_books} авторів={pub.n_authors}")
print("  з distinct=True:")
for pub in right:
    print(f"    {pub.name:<22} книг={pub.n_books} авторів={pub.n_authors}")

print("\n=== 9. annotate з F: обчислюване поле ===")
value = Book.objects.annotate(stock_value=F("price") * F("stock")).order_by(
    "-stock_value"
)
for book in value[:4]:
    print(f"  {book.title:<32} {book.price} × {book.stock} = {book.stock_value}")

print("\n=== 10. Агрегат по M:N: скільки книг у кожного автора ===")
authors = Author.objects.annotate(n=Count("books")).order_by("-n", "name")
for author in authors:
    print(f"  {author.name:<22} книг={author.n}")

print("\n=== 11. values + annotate = GROUP BY по полю ===")
by_genre = (
    Book.objects.values("genre")
    .annotate(n=Count("id"), avg=Avg("price"))
    .order_by("-n")
)
for row in by_genre:
    print(f"  {row['genre']}: книг={row['n']} середня={row['avg']:.2f}")
