"""Селекти на моделі Student із проєкту викладача (урок 10).

Скрипт підключається до `Урок 10/практика/DjangoProject`, досіває
студентів (ідемпотентно, за e-mail) і показує кожен вид SELECT разом
із SQL, який Django згенерував.

Запуск: python student_selects.py
"""
import os
import sys

BASE = r"d:\PY\Урок 10\практика\DjangoProject"
sys.path.insert(0, BASE)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "DjangoProject.settings")

import django  # noqa: E402

django.setup()

from django.db.models import Avg, Count, Max, Min, Q, Value  # noqa: E402
from django.db.models.functions import Concat, Length  # noqa: E402

from my_app.models import Student  # noqa: E402

DATA = [
    ("Олена", "Ковальчук", "olena@example.com", 21, True),
    ("Петро", "Шевченко", "petro@example.com", 19, True),
    ("Марія", "Бондаренко", "maria@example.com", 25, True),
    ("Андрій", "Ткаченко", "andriy@example.com", 33, False),
    ("Софія", "Мельник", "sofia@example.com", 19, True),
    ("Дмитро", "Кравченко", "dmytro@example.com", 41, False),
    ("Наталія", "Поліщук", "natalia@example.com", 28, True),
]

for first, last, email, age, active in DATA:
    Student.objects.get_or_create(
        email=email,
        defaults={
            "first_name": first,
            "last_name": last,
            "age": age,
            "is_active": active,
        },
    )

print("студентів у базі:", Student.objects.count())


def show(label: str, qs) -> None:
    """Друкує назву, результат і SQL."""
    print(f"\n--- {label} ---")
    print("  результат:", list(qs))
    print("  SQL:", " ".join(str(qs.query).split())[:200])


print("\n=== 1. Усі рядки ===")
print("  Student.objects.all():", list(Student.objects.all()))

print("\n=== 2. Один рядок: get ===")
student = Student.objects.get(email="olena@example.com")
print("  get(email=...):", student, "| вік:", student.age)
try:
    Student.objects.get(age=19)
except Student.MultipleObjectsReturned as err:
    print("  get(age=19):", type(err).__name__, "-", str(err)[:55])
try:
    Student.objects.get(pk=999)
except Student.DoesNotExist:
    print("  get(pk=999): Student.DoesNotExist")

print("\n  Безпечніші варіанти:")
print("  filter(age=19).first():", Student.objects.filter(age=19).first())
print("  filter(pk=999).first():", Student.objects.filter(pk=999).first())

print("\n=== 3. WHERE: відбір ===")
show("filter(is_active=True)", Student.objects.filter(is_active=True))
show("filter(age__gte=25)", Student.objects.filter(age__gte=25))
show("exclude(is_active=True)", Student.objects.exclude(is_active=True))
show(
    "filter(last_name__startswith='К')",
    Student.objects.filter(last_name__startswith="К"),
)

print("\n=== 4. Q: АБО ===")
show(
    "молодші 20 АБО неактивні",
    Student.objects.filter(Q(age__lt=20) | Q(is_active=False)),
)

print("\n=== 5. ORDER BY і LIMIT ===")
show("order_by('-age')[:3]", Student.objects.order_by("-age")[:3])
show(
    "order_by('last_name', 'first_name')",
    Student.objects.order_by("last_name", "first_name"),
)

print("\n=== 6. Окремі колонки ===")
print(
    "  values('first_name', 'age'):",
    list(Student.objects.values("first_name", "age")[:3]),
)
print(
    "  values_list('email', flat=True):",
    list(Student.objects.values_list("email", flat=True)[:3]),
)
print(
    "  only('first_name') SQL:",
    " ".join(str(Student.objects.only("first_name").query).split())[:120],
)

print("\n=== 7. Підсумки ===")
print("  aggregate:", Student.objects.aggregate(
    скільки=Count("id"), середній_вік=Avg("age"),
    наймолодший=Min("age"), найстарший=Max("age"),
))

print("\n=== 8. GROUP BY: скільки студентів кожного віку ===")
by_age = (
    Student.objects.order_by()
    .values("age")
    .annotate(n=Count("id"))
    .order_by("-n", "age")
)
for row in by_age:
    print(f"  вік {row['age']}: {row['n']}")
print("  SQL:", " ".join(str(by_age.query).split()))

print("\n=== 9. GROUP BY по обчисленому полю: активні / неактивні ===")
for row in Student.objects.order_by().values("is_active").annotate(n=Count("id")):
    print("  is_active =", row["is_active"], "->", row["n"])

print("\n=== 10. Обчислювані колонки ===")
full = Student.objects.annotate(
    повне=Concat("first_name", Value(" "), "last_name"),
    довжина=Length("last_name"),
).order_by("-довжина")
for s in full[:3]:
    print(f"  {s.повне:<24} прізвище з {s.довжина} літер")

print("\n=== 11. exists / count — без витягування рядків ===")
print("  є хоч один 41-річний?", Student.objects.filter(age=41).exists())
print("  скільки активних?", Student.objects.filter(is_active=True).count())

print("\n=== 12. Ланцюжок — один SQL ===")
qs = (
    Student.objects.filter(is_active=True)
    .exclude(age__lt=20)
    .order_by("age")
    .values_list("first_name", "age")
)
print("  результат:", list(qs))
print("  SQL:", " ".join(str(qs.query).split()))
