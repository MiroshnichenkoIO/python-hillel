from decimal import Decimal

import pytest
from django.db import IntegrityError
from django.utils import translation

from shop.models import Product, Category
from shop.tests.factories import ProductFactory, CategoryFactory


@pytest.mark.django_db
class TestCategory:
    """Категорія."""

    def test_str(self) -> None:
        """Назва."""
        # Generated with AI, reviewed and modified
        category = CategoryFactory(name="Поезія")
        assert str(category) == "Поезія"

    def test_slug_unique(self) -> None:
        """Унікальний слаг."""
        # Generated with AI, reviewed and modified
        CategoryFactory(slug="poetry")
        with pytest.raises(IntegrityError):
            CategoryFactory(slug="poetry")

    def test_products_related_name(self) -> None:
        """Товари категорії."""
        # Generated with AI, reviewed and modified
        category = CategoryFactory()
        ProductFactory.create_batch(3, category=category)
        assert category.products.count() == 3

    def test_verbose_name(self) -> None:
        """Переклад."""
        # Generated with AI, reviewed and modified
        with translation.override("en"):
            assert Category._meta.verbose_name_plural == "categories"


@pytest.mark.django_db
class TestProduct:
    """Товар."""

    def test_str(self) -> None:
        """Назва."""
        # Generated with AI, reviewed and modified
        assert str(ProductFactory(name="Кобзар")) == "Кобзар"

    def test_absolute_url(self) -> None:
        """Посилання."""
        # Generated with AI, reviewed and modified
        product = ProductFactory()
        assert product.get_absolute_url() == f"/products/{product.pk}/"

    def test_defaults(self) -> None:
        """Значення за замовчуванням."""
        # Generated with AI, reviewed and modified
        product = Product.objects.create(
            name="Енеїда", category=CategoryFactory()
        )
        product = Product.objects.with_prices().get(pk=product.pk)
        assert product.price is None
        assert product.stock == 0
        assert product.unit == "шт"
        assert product.vat_rate == "20"
        assert product.description == ""
        assert product.created_at is not None

    def test_price_decimal(self) -> None:
        """Ціна."""
        # Generated with AI, reviewed and modified
        product = ProductFactory(price=Decimal("120.50"))
        assert product.price == Decimal("120.50")

    def test_cascade_delete(self) -> None:
        """Видалення з категорією."""
        # Generated with AI, reviewed and modified
        product = ProductFactory()
        product.category.delete()
        assert not Product.objects.filter(pk=product.pk).exists()
