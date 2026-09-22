"""Крок 9. Менеджери: що таке `objects` і як зробити свій.

Запуск: python step_09_managers.py
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "orm_lab.settings")
django.setup()

from django.db import models  # noqa: E402

from library.models import Author, Book, Publisher  # noqa: E402

print("=== 1. Що таке Book.objects ===")
print("  Book.objects        :", Book.objects)
print("  тип                 :", type(Book.objects).__name__)
print("  Book.objects.all()  ->", type(Book.objects.all()).__name__)
print("  Book.objects.filter()->", type(Book.objects.filter(pk=1)).__name__)
print("  методів у менеджера :", len([n for n in dir(Book.objects)
                                      if not n.startswith("_")]))

print("\n=== 2. Менеджер живе на КЛАСІ, не на об'єкті ===")
book = Book.objects.first()
try:
    book.objects.all()
except AttributeError as err:
    print("  book.objects ->", type(err).__name__, ":", err)
print("  це навмисно: щоб не плутати «всі книги» і «ця книга»")

print("\n=== 3. Django додає objects САМ, якщо не оголосити жодного ===")


class Ghost(models.Model):
    """Модель лише для демонстрації — таблиці немає."""

    name = models.CharField(max_length=10)

    class Meta:
        app_label = "library"
        managed = False


print("  у Ghost не написано objects, а атрибут є:", Ghost.objects)


class GhostTwo(models.Model):
    """А тут оголошений СВІЙ менеджер під іншим іменем."""

    name = models.CharField(max_length=10)
    people = models.Manager()

    class Meta:
        app_label = "library"
        managed = False


print("  GhostTwo.people:", GhostTwo.people)
print("  GhostTwo має objects?", hasattr(GhostTwo, "objects"))
print("  ^ ПАСТКА: оголосив свій менеджер — автоматичний objects ЗНИКАЄ")

print("\n=== 4. Два менеджери на одній моделі ===")
print("  Book.objects.count()   :", Book.objects.count(), "— усі книги")
print("  Book.available.count() :", Book.available.count(), "— лише в наявності")
print("  available бачить:", [b.title for b in Book.available.all()])

print("\n=== 5. Менеджер підміняє БАЗОВУ вибірку, фільтри додаються поверх ===")
qs = Book.available.filter(genre="FAN")
print("  Book.available.filter(genre='FAN'):", [b.title for b in qs])
print("  SQL:", " ".join(str(qs.query).split()).split("WHERE")[1][:110])

print("\n=== 6. Хто такий _default_manager ===")
print("  Book._default_manager:", Book._default_manager)
print("  Book._base_manager   :", Book._base_manager)
print("  усі менеджери        :", [m.name for m in Book._meta.managers])
print("  ^ перший ОГОЛОШЕНИЙ у класі стає _default_manager")

print("\n=== 7. Manager проти QuerySet.as_manager() ===")
print("  BookQuerySet методи ланцюжаться:")
chained = Book.objects.active().in_stock().cheaper_than(500)
print("   ", [b.title for b in chained])
print("  а метод Manager'а — ні:")
print("    Book.available.total_value() =", Book.available.total_value())
try:
    Book.available.total_value().filter(genre="FAN")
except AttributeError as err:
    print("    .filter() після нього ->", type(err).__name__, ":", str(err)[:60])

print("\n=== 8. Менеджер зв'язку — теж менеджер ===")
publisher = Publisher.objects.get(name="А-ба-ба-га-ла-ма-га")
print("  publisher.books         :", type(publisher.books).__name__)
print("  publisher.books.all()   :", [b.title for b in publisher.books.all()])
print("  publisher.books.count() :", publisher.books.count())
author = Author.objects.get(name="Джон Толкін")
print("  author.books (M:N)      :", type(author.books).__name__)

print("\n=== 9. ПАСТКА: зв'язок НЕ використовує твій фільтруючий менеджер ===")
print("  Book.available бачить книг:", Book.available.count())
print("  а publisher.books.all()   :", [b.title for b in publisher.books.all()])
print("  ^ 'Хроніки Нарнії' (stock=0) тут Є — зв'язок бере _base_manager,")
print("    тому фільтруючий менеджер даних не приховує")

print("\n=== 10. Навіщо це в житті ===")
print("  Book.objects   — адмінка, звіти, міграції: ВСІ рядки")
print("  Book.available — вітрина магазину: лише те, що можна купити")
print("  Правило: перший (default) менеджер НЕ має нічого ховати,")
print("  інакше адмінка й dumpdata побачать неповні дані.")
