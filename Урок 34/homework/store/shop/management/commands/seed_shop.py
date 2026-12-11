from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandParser
from django.db import transaction

from shop.images import PRODUCT_IMAGES
from shop.models import Barcode, Category, Product
from shop.services import set_price, set_stock


class Command(BaseCommand):
    help = "Заповнює магазин категоріями, товарами та користувачами"

    categories = [
        ("Детектив", "detektiv"),
        ("Фентезі", "fentezi"),
    ]

    products = [
        ("Вбивство у Східному експресі", "Агата Крісті", 500, 3, "detektiv"),
        ("Смерть на Нілі", "Агата Крісті", 450, 0, "detektiv"),
        ("І не лишилось жодного", "Агата Крісті", 350, 7, "detektiv"),
        ("Володар перснів", "Джон Толкін", 700, 2, "fentezi"),
        ("Хроніки Нарнії", "Клайв Льюїс", 600, 0, "fentezi"),
    ]

    def add_arguments(self, parser: CommandParser) -> None:
        """Параметри."""
        parser.add_argument(
            "--users", action="store_true", help="Без товарів-прикладів"
        )

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        """Заповнення."""
        if not options["users"]:
            self.add_products()
        self.add_users()

    def add_products(self) -> None:
        """Категорії і товари."""
        category_objects = {}

        for name, slug in self.categories:
            category, _ = Category.objects.get_or_create(
                slug=slug, defaults={"name": name}
            )
            category_objects[slug] = category
        self.stdout.write(
            self.style.SUCCESS(f"Категорій: {len(category_objects)}")
        )

        created_products = 0

        for number, row in enumerate(self.products, start=1):
            name, brand, price, stock, slug = row
            product, was_created = Product.objects.get_or_create(
                name=name,
                defaults={
                    "brand": brand,
                    "sku": f"BOOK-{number:03}",
                    "category": category_objects[slug],
                    "image_url": PRODUCT_IMAGES.get(name, ""),
                },
            )
            if was_created:
                set_price(product, price)
                set_stock(product, stock)
                Barcode.objects.create(
                    product=product, code=f"2000000000{number:03}"
                )
                created_products += 1
        self.stdout.write(
            self.style.SUCCESS(f"Створено товарів: {created_products}")
        )

    def add_users(self) -> None:
        """Групи і користувачі."""
        managers, _ = Group.objects.get_or_create(name="Менеджери")
        managers.permissions.set(
            Permission.objects.filter(
                codename__in=[
                    "add_product",
                    "change_product",
                    "delete_product",
                    "add_importbatch",
                    "view_sale",
                    "view_order",
                    "change_order",
                    "view_orderitem",
                ]
            )
        )
        importers, _ = Group.objects.get_or_create(name="Імпорт")
        importers.permissions.set(
            Permission.objects.filter(codename="add_importbatch")
        )
        buyers, _ = Group.objects.get_or_create(name="Покупці")

        cashiers, _ = Group.objects.get_or_create(name="Касири")
        cashiers.permissions.set(
            Permission.objects.filter(codename="add_sale")
        )
        seniors, _ = Group.objects.get_or_create(name="Старші касири")
        seniors.permissions.set(
            Permission.objects.filter(codename__in=["add_sale", "refund_sale"])
        )

        User = get_user_model()

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                "admin", "", settings.SEED_PASSWORD or "admin"
            )

        for username, group in (
            ("manager", managers),
            ("buyer", buyers),
            ("cashier", cashiers),
            ("senior", seniors),
        ):
            if not User.objects.filter(username=username).exists():
                user = User.objects.create_user(
                    username, "", settings.SEED_PASSWORD or "pass12345"
                )
                user.groups.add(group)
        User.objects.filter(username="manager").update(is_staff=True)

        self.stdout.write(
            self.style.SUCCESS(f"Користувачів: {User.objects.count()}")
        )
