import random

from django.core.management.base import BaseCommand
from django.db import transaction

from store.models import Category, Product


class Command(BaseCommand):
    help = "Заповнює магазин категоріями та товарами"

    categories = [
        ("Смартфони", "smartphones", "Мобільні телефони"),
        ("Ноутбуки", "laptops", "Портативні комп'ютери"),
        ("Навушники", "headphones", "Дротові та бездротові навушники"),
        ("Аксесуари", "accessories", "Чохли, кабелі, зарядки"),
    ]

    brands = ["Apple", "Samsung", "Xiaomi", "Lenovo", "Sony", "JBL"]

    product_types = {
        "smartphones": ["Phone", "Phone Pro", "Phone Lite"],
        "laptops": ["Book", "Book Air", "Book Pro"],
        "headphones": ["Buds", "Headset", "Earphones"],
        "accessories": ["Case", "Cable", "Charger", "Power Bank"],
    }

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(42)

        category_objects = {}

        for name, slug, description in self.categories:
            category, _ = Category.objects.get_or_create(slug=slug, defaults={
                "name": name,
                "description": description,
            },
                                                         )
            category_objects[slug] = category
        self.stdout.write(self.style.SUCCESS(f'Категорій доступно: {len(category_objects)}'))

        created_products = 0

        for category_slug, category in category_objects.items():
            product_type_options = self.product_types[category_slug]

            for number in range(1, 26):
                brand = self.brands[(number - 1) % len(self.brands)]
                product_type = product_type_options[(number - 1) % len(product_type_options)]

                name = f"{brand} {product_type} {number:03d}"
                slug = f"{category_slug}-product-{number:03d}"
                price = rng.randint(20, 2000) + rng.choice([0, 49, 99])
                stock = rng.randint(0, 150)

                product, was_created = Product.objects.get_or_create(
                    slug=slug,
                    defaults={
                        "category": category,
                        "name": name,
                        "price": price,
                        "stock": stock,
                    },
                )
                if was_created:
                    created_products += 1

        self.stdout.write(self.style.SUCCESS(f'Створено товарів: {created_products}'))
