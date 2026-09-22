"""Тестові дані: admin/admin, 3 видавництва, 6 авторів, 8 книг.

Запуск: python seed.py
"""
import datetime
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402

from library.models import (  # noqa: E402
    Author,
    Authorship,
    Book,
    BookDetail,
    Publisher,
)

User = get_user_model()

admin, created = User.objects.get_or_create(
    username="admin", defaults={"is_staff": True, "is_superuser": True}
)
if created:
    admin.set_password("admin")
    admin.save()
    print("створено суперкористувача admin / admin")

if Book.objects.exists():
    print("дані вже є, книг у базі:", Book.objects.count())
    raise SystemExit

folio = Publisher.objects.create(name="Фоліо", country="Україна", founded=1991)
ababa = Publisher.objects.create(name="А-ба-ба-га-ла-ма-га", founded=1992)
ksd = Publisher.objects.create(name="КСД", country="Україна", founded=2000)

christie = Author.objects.create(name="Агата Крісті", birth_year=1890)
tolkien = Author.objects.create(name="Джон Толкін", birth_year=1892)
lewis = Author.objects.create(name="Клайв Льюїс", birth_year=1898)
strugatsky_a = Author.objects.create(name="Аркадій Стругацький", birth_year=1925)
strugatsky_b = Author.objects.create(name="Борис Стругацький", birth_year=1933)
morozov = Author.objects.create(name="Олег Морозов", birth_year=1970)

books = [
    # (title, slug, genre, price, pages, stock, published, publisher)
    ("Вбивство у «Східному експресі»", "orient-express", Book.Genre.DETECTIVE,
     500, 320, 3, datetime.date(1934, 1, 1), folio),
    ("Смерть на Нілі", "nile", Book.Genre.DETECTIVE,
     450, 288, 0, datetime.date(1937, 11, 1), folio),
    ("І не лишилось жодного", "none-left", Book.Genre.DETECTIVE,
     350, 272, 7, datetime.date(1939, 11, 6), ksd),
    ("Володар перснів", "lotr", Book.Genre.FANTASY,
     700, 1200, 2, datetime.date(1954, 7, 29), ababa),
    ("Гобіт", "hobbit", Book.Genre.FANTASY,
     420, 310, 12, datetime.date(1937, 9, 21), ababa),
    ("Хроніки Нарнії", "narnia", Book.Genre.FANTASY,
     600, 768, 0, datetime.date(1950, 10, 16), ababa),
    ("Пікнік на узбіччі", "picnic", Book.Genre.SCIFI,
     380, 224, 5, datetime.date(1972, 1, 1), ksd),
    ("Важко бути богом", "hard-to-be-god", Book.Genre.SCIFI,
     360, 240, 1, datetime.date(1964, 1, 1), ksd),
]

created_books = {}
for title, slug, genre, price, pages, stock, published, publisher in books:
    book = Book.objects.create(
        title=title,
        slug=slug,
        genre=genre,
        price=price,
        pages=pages,
        stock=stock,
        published=published,
        publisher=publisher,
        description=f"Опис книги «{title}».",
    )
    created_books[slug] = book

# M:N через проміжну модель: у «Пікніка» двоє авторів і перекладач.
links = [
    ("orient-express", christie, Authorship.Role.AUTHOR),
    ("nile", christie, Authorship.Role.AUTHOR),
    ("none-left", christie, Authorship.Role.AUTHOR),
    ("lotr", tolkien, Authorship.Role.AUTHOR),
    ("hobbit", tolkien, Authorship.Role.AUTHOR),
    ("narnia", lewis, Authorship.Role.AUTHOR),
    ("picnic", strugatsky_a, Authorship.Role.AUTHOR),
    ("picnic", strugatsky_b, Authorship.Role.COAUTHOR),
    ("picnic", morozov, Authorship.Role.TRANSLATOR),
    ("hard-to-be-god", strugatsky_a, Authorship.Role.AUTHOR),
    ("hard-to-be-god", strugatsky_b, Authorship.Role.COAUTHOR),
]
for slug, author, role in links:
    Authorship.objects.create(book=created_books[slug], author=author, role=role)

# 1:1 — не в кожної книги є деталі.
BookDetail.objects.create(
    book=created_books["lotr"], isbn="978-617-585-001-1", weight_g=1400
)
BookDetail.objects.create(
    book=created_books["hobbit"], isbn="978-617-585-002-8", weight_g=520,
    cover="м'яка",
)

print("видавництв:", Publisher.objects.count())
print("авторів:", Author.objects.count())
print("книг:", Book.objects.count())
print("зв'язків книга-автор:", Authorship.objects.count())
