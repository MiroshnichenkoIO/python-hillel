import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from store.models import Category, Product, Review

CATEGORIES = {
    ("Смартфони", "phones"): [
        ("iPhone 16", "iphone-16", "45999.00"),
        ("Samsung Galaxy S25", "galaxy-s25", "38999.00"),
        ("Google Pixel 9", "pixel-9", "32999.00"),
        ("Xiaomi 15", "xiaomi-15", "27999.00"),
        ("Motorola Edge 50", "motorola-edge-50", "15999.00"),
        ("Nothing Phone 3", "nothing-phone-3", "21999.00"),
        ("OnePlus 13", "oneplus-13", "29999.00"),
    ],
    ("Ноутбуки", "laptops"): [
        ("MacBook Air M4", "macbook-air-m4", "54999.00"),
        ("Lenovo ThinkPad X1", "thinkpad-x1", "62999.00"),
        ("ASUS Zenbook 14", "zenbook-14", "41999.00"),
        ("Dell XPS 13", "dell-xps-13", "57999.00"),
        ("Acer Swift Go", "acer-swift-go", "33999.00"),
        ("HP Pavilion 15", "hp-pavilion-15", "26999.00"),
        ("MSI Modern 14", "msi-modern-14", "21999.00"),
    ],
    ("Навушники", "headphones"): [
        ("AirPods Pro 2", "airpods-pro-2", "10999.00"),
        ("Sony WH-1000XM5", "sony-wh-1000xm5", "13999.00"),
        ("JBL Tune 770NC", "jbl-tune-770nc", "4299.00"),
        ("Bose QuietComfort", "bose-qc", "14999.00"),
        ("Marshall Major V", "marshall-major-v", "6499.00"),
        ("Sennheiser Momentum 4", "momentum-4", "12999.00"),
    ],
}

AUTHORS = ["Іван", "Олена", "Петро", "Марія", "Андрій", "Оксана"]

TEXTS = {
    1: "Розчарування, не рекомендую.",
    2: "Є суттєві недоліки.",
    3: "Нормально за свої гроші.",
    4: "Добрий товар, задоволений.",
    5: "Чудово, купуйте!",
}


class Command(BaseCommand):
    """Заповнення бази."""

    help = "Заповнює магазин категоріями, товарами та відгуками"

    def add_arguments(self, parser) -> None:
        """Аргументи команди."""
        parser.add_argument(
            "--reviews",
            type=int,
            default=4,
            help="Максимум відгуків на товар",
        )

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        """Запуск команди."""
        random.seed(17)
        max_reviews: int = options["reviews"]

        Review.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        for (cat_name, cat_slug), products in CATEGORIES.items():
            category = Category.objects.create(name=cat_name, slug=cat_slug)
            for name, slug, price in products:
                product = Product.objects.create(
                    category=category,
                    name=name,
                    slug=slug,
                    price=Decimal(price),
                    stock=random.randint(0, 30),
                    is_active=random.random() > 0.15,
                )
                for _ in range(random.randint(0, max_reviews)):
                    rating = random.randint(1, 5)
                    Review.objects.create(
                        product=product,
                        author=random.choice(AUTHORS),
                        rating=rating,
                        text=TEXTS[rating],
                    )

        self.stdout.write(self.style.SUCCESS(
            f"Категорій: {Category.objects.count()}, "
            f"товарів: {Product.objects.count()}, "
            f"відгуків: {Review.objects.count()}"
        ))
