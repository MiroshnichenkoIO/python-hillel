"""Крок 4. Три види зв'язків: 1:N, M:N через проміжну модель, 1:1.

Запуск: python step_04_relations.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db.models import ProtectedError  # noqa: E402

from library.models import Author, Authorship, Book, Publisher  # noqa: E402

print("=== 1. ForeignKey: вперед — один об'єкт ===")
book = Book.objects.get(slug="lotr")
print("  book.publisher_id:", book.publisher_id, "(колонка в таблиці)")
print("  book.publisher   :", book.publisher, "(об'єкт, окремий SELECT)")

print("\n=== 2. Зворотний бік: related_name — це менеджер, не список ===")
ababa = Publisher.objects.get(name="А-ба-ба-га-ла-ма-га")
print("  type(ababa.books):", type(ababa.books).__name__)
print("  ababa.books.all():", [b.title for b in ababa.books.all()])
print("  ababa.books.count():", ababa.books.count())
print("  можна фільтрувати:", [b.title for b in ababa.books.filter(stock__gt=0)])

print("\n=== 3. on_delete=PROTECT не дає видалити видавництво з книгами ===")
try:
    ababa.delete()
except ProtectedError as err:
    print("  ProtectedError:", str(err)[:110])

print("\n=== 4. ManyToMany через проміжну модель ===")
picnic = Book.objects.get(slug="picnic")
print("  picnic.authors.all():", [a.name for a in picnic.authors.all()])
print("  з ролями (через Authorship):")
for link in picnic.authorship_set.select_related("author"):
    print(f"    {link.author.name:<22} {link.get_role_display()}")

print("\n  зворотний бік — книги автора:")
strugatsky = Author.objects.get(name="Аркадій Стругацький")
print("  ", [b.title for b in strugatsky.books.all()])

print("\n=== 5. through: як додати зв'язок ===")
lewis = Author.objects.get(name="Клайв Льюїс")

# Спосіб 1 — явно створити рядок проміжної моделі (працює завжди).
link = Authorship.objects.create(
    book=picnic, author=lewis, role=Authorship.Role.TRANSLATOR
)
print("  через Authorship.objects.create:", link)
link.delete()

# Спосіб 2 — add() з through_defaults (дозволено з Django 4.1).
picnic.authors.add(lewis, through_defaults={"role": Authorship.Role.TRANSLATOR})
print("  через add(through_defaults=...):", [a.name for a in picnic.authors.all()])

# Прибираємо за собою: remove() видаляє рядок проміжної таблиці.
picnic.authors.remove(lewis)
print("  після remove():", [a.name for a in picnic.authors.all()])

print("\n=== 6. OneToOne: як FK, але з unique ===")
print("  book.detail.isbn:", book.detail.isbn, "| вага:", book.detail.weight_g)
narnia = Book.objects.get(slug="narnia")
try:
    print(narnia.detail)
except Book.detail.RelatedObjectDoesNotExist as err:
    print("  у «Хронік Нарнії» деталей немає:", type(err).__name__)
print(
    "  книги без деталей:",
    list(Book.objects.filter(detail__isnull=True).values_list("title", flat=True)),
)

print("\n=== 7. Створення через зворотний бік ===")
new_book = ababa.books.create(
    title="Казки народів світу", slug="kazky", price=250, pages=180
)
print("  створено:", new_book, "| видавництво підставилось:", new_book.publisher)
new_book.delete()
