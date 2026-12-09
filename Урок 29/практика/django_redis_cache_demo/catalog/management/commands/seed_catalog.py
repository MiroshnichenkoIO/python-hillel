from decimal import Decimal
from django.core.management.base import BaseCommand
from catalog.models import Category, Product


class Command(BaseCommand):

    def handle(self, *args, **options):
        categories_data = [
            ("Laptops", "laptops", "Portable computers"),
            ("Smartphones", "smartphones", "Mobile devices"),
            ("Monitors", "monitors", "Computer displays"),
            ("Accessories", "accessories", "Computer accessories"),
            ("Components", "components", "PC components")
        ]
        categories = {}
        for name, slug, description in categories_data:
            category, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": description,
                }
            )
            categories[slug] = category
        products_data = [
            ("Laptop Pro 15", "laptop-pro-15", 'laptops', "45999.00", 12),
            ("Laptop Air 14", "laptop-air-14", 'laptops', "38999.00", 8),
            ("Smartphone X", "smartphone-x", 'smartphones', "32999.00", 25),
            ("Smartphone Mini", "smartphone-mini", 'smartphones', "21999.00", 15),
            ("Monitor 27", "monitor-27", 'monitors', "11999.00", 10),
            ("Monitor UltraWide", "monitor-ultrawide", 'accessories', "899.00", 50),
            ("Mechanical Keyboard", "mechanical-keyboard", 'accessories', "2499.00", 30),
            ("SSD 1TB", "ssd-1tb", 'components', "3999.00", 20),
            ("RAM 32GB", "ram-32gb", 'components', "4599.00", 18),
        ]
        for name, slug, category_slug, price, stock in products_data:
            Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "category": categories[category_slug],
                    "description": f"Description for {name}",
                    "price": Decimal(price),
                    "stock": stock,
                    "is_active": True,
                }
            )
        self.stdout.write(self.style.SUCCESS("Successfully populated database with random data"))
