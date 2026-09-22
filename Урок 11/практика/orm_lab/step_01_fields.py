"""Крок 1. Поля, choices, Meta і те, як обмеження працюють у базі.

Запуск: python step_01_fields.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import IntegrityError, transaction  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402

from library.models import Book, Publisher  # noqa: E402

print("=== 1. Список полів моделі (інтроспекція) ===")
for field in Book._meta.get_fields():
    kind = type(field).__name__
    print(f"  {field.name:<12} {kind}")

print("\n=== 2. choices: у базі код, на екрані підпис ===")
book = Book.objects.get(slug="lotr")
print("  book.genre               =", book.genre)
print("  book.get_genre_display() =", book.get_genre_display())
print("  Book.Genre.FANTASY       =", repr(Book.Genre.FANTASY))
print("  фільтр по коду:", Book.objects.filter(genre=Book.Genre.FANTASY).count())

print("\n=== 3. verbose_name і Meta ===")
print("  verbose_name        :", Book._meta.verbose_name)
print("  verbose_name_plural :", Book._meta.verbose_name_plural)
print("  db_table            :", Book._meta.db_table)
print("  ordering            :", Book._meta.ordering)
print("  назва поля price    :", Book._meta.get_field("price").verbose_name)

print("\n=== 4. CheckConstraint: база не пускає ціну <= 0 ===")
try:
    with transaction.atomic():
        Book.objects.create(title="Дарма", slug="free", price=0)
except IntegrityError as err:
    print("  IntegrityError:", err)

print("\n=== 5. UniqueConstraint: та сама назва в того самого видавництва ===")
folio = Publisher.objects.get(name="Фоліо")
try:
    with transaction.atomic():
        Book.objects.create(
            title="Смерть на Нілі", slug="nile-2", price=100, publisher=folio
        )
except IntegrityError as err:
    print("  IntegrityError:", err)

print("  але в іншому видавництві — можна:")
ksd = Publisher.objects.get(name="КСД")
dup = Book.objects.create(
    title="Смерть на Нілі", slug="nile-ksd", price=400, publisher=ksd
)
print("  створено:", dup.pk, dup, "/", dup.publisher)
dup.delete()

print("\n=== 6. full_clean() — перевірка в Python ДО походу в базу ===")
draft = Book(title="Чернетка", slug="draft", price=10, genre="XXX")
try:
    draft.full_clean()
except ValidationError as err:
    print("  ValidationError:", err.message_dict)

print("\n=== 7. auto_now_add проти auto_now ===")
book.refresh_from_db()
print("  created_at:", book.created_at)
print("  updated_at:", book.updated_at)
book.save()
book.refresh_from_db()
print("  після save() updated_at:", book.updated_at)
