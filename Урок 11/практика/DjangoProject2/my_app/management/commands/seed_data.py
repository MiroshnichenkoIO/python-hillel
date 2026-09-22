"""Заповнення."""
from argparse import ArgumentParser
from decimal import Decimal
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from my_app.models import Order, OrderItem, Product, Warehouse, WarehouseStock

WAREHOUSES: list[tuple[str, str, bool]] = [
    ("Центральний", "Київ", True),
    ("Лівобережний", "Київ", True),
    ("Південний", "Одеса", True),
    ("Старий", "Харків", False),
]

PRODUCTS: list[tuple[str, str, str, bool]] = [
    ("SKU-001", "Зошит", "45.50", True),
    ("SKU-002", "Ноутбук", "32000.00", True),
    ("SKU-003", "Рюкзак", "850.00", True),
    ("SKU-004", "Монітор", "9500.00", True),
    ("SKU-005", "Ручка", "25.00", True),
    ("SKU-006", "Принтер", "7800.00", False),
    ("SKU-007", "Сервер", "150000.00", True),
]

STOCKS: list[tuple[str, str, int, int]] = [
    ("Центральний", "SKU-001", 500, 100),
    ("Центральний", "SKU-002", 10, 2),
    ("Центральний", "SKU-003", 5, 4),
    ("Лівобережний", "SKU-003", 2, 0),
    ("Центральний", "SKU-005", 0, 0),
    ("Південний", "SKU-005", 2, 0),
    ("Південний", "SKU-004", 8, 1),
    ("Центральний", "SKU-006", 3, 0),
]

ORDERS: list[tuple[str, str, list[tuple[str, int]]]] = [
    ("Центральний", Order.Status.PENDING, [("SKU-001", 20), ("SKU-002", 1)]),
    ("Центральний", Order.Status.PROCESSING, [("SKU-003", 3)]),
    ("Південний", Order.Status.SHIPPED, [("SKU-004", 1), ("SKU-005", 2)]),
    ("Центральний", Order.Status.CANCELLED, [("SKU-001", 5)]),
]


class Command(BaseCommand):
    """Сідер."""

    help = "Заповнює базу тестовими даними (ідемпотентно)"

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Аргументи."""
        parser.add_argument(
            "--clear",
            action="store_true",
            help="видалити замовлення перед заповненням",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        """Запуск."""
        if options["clear"]:
            deleted, _ = Order.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"видалено об'єктів: {deleted}"))

        self.create_warehouses()
        self.create_products()
        self.create_stocks()
        self.create_orders()

        self.stdout.write(
            self.style.SUCCESS(
                f"складів: {Warehouse.objects.count()} | "
                f"товарів: {Product.objects.count()} | "
                f"залишків: {WarehouseStock.objects.count()} | "
                f"замовлень: {Order.objects.count()}"
            )
        )

    def create_warehouses(self) -> None:
        """Склади."""
        for name, city, is_active in WAREHOUSES:
            Warehouse.objects.update_or_create(
                name=name, defaults={"city": city, "is_active": is_active}
            )

    def create_products(self) -> None:
        """Товари."""
        for sku, title, price, is_active in PRODUCTS:
            Product.objects.update_or_create(
                sku=sku,
                defaults={
                    "title": title,
                    "base_price": Decimal(price),
                    "is_active": is_active,
                },
            )

    def create_stocks(self) -> None:
        """Залишки."""
        for warehouse_name, sku, quantity, reserved in STOCKS:
            WarehouseStock.objects.update_or_create(
                warehouse=Warehouse.objects.get(name=warehouse_name),
                product=Product.objects.get(sku=sku),
                defaults={"quantity": quantity, "reserved_quantity": reserved},
            )

    def create_orders(self) -> None:
        """Замовлення."""
        if Order.objects.exists():
            return
        for warehouse_name, status, items in ORDERS:
            order = Order.objects.create(
                warehouse=Warehouse.objects.get(name=warehouse_name), status=status
            )
            for sku, quantity in items:
                product = Product.objects.get(sku=sku)
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price_at_order=product.base_price,
                )
