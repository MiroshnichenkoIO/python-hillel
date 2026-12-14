from decimal import Decimal

import pytest
from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from shop.caching import product_key, get_product
from shop.models import Product
from shop.services import set_price, set_stock
from shop.tests.factories import ProductFactory


@pytest.mark.django_db
class TestLowLevelCache:
    """Кеш товару."""

    def test_second_call_without_queries(
        self, product: Product, django_assert_num_queries
    ) -> None:
        """Без запитів."""
        # Generated with AI, reviewed and modified
        with django_assert_num_queries(1):
            get_product(product.pk)
        with django_assert_num_queries(0):
            cached = get_product(product.pk)
        assert cached.category.name == product.category.name

    def test_save_clears_product(self, product: Product) -> None:
        """Зміна товару."""
        # Generated with AI, reviewed and modified
        get_product(product.pk)
        set_price(product, Decimal("999.00"))
        assert cache.get(product_key(product.pk)) is None
        assert get_product(product.pk).price == Decimal("999.00")

    def test_delete_clears_product(self, product: Product) -> None:
        """Видалення товару."""
        # Generated with AI, reviewed and modified
        pk = product.pk
        get_product(pk)
        product.delete()
        with pytest.raises(Product.DoesNotExist):
            get_product(pk)

    def test_category_rename_clears_product(self, product: Product) -> None:
        """Зміна категорії."""
        # Generated with AI, reviewed and modified
        get_product(product.pk)
        product.category.name = "Класика"
        product.category.save()
        assert get_product(product.pk).category.name == "Класика"

    def test_detail_page_uses_cache(self, client, product: Product) -> None:
        """Сторінка товару."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:product_detail", args=[product.pk])
        client.get(url)
        with CaptureQueriesContext(connection) as queries:
            response = client.get(url)
        assert "Кобзар" in response.content.decode()
        assert not [q for q in queries if "shop_product" in q["sql"]]

    def test_detail_404(self, client) -> None:
        """Немає товару."""
        # Generated with AI, reviewed and modified
        response = client.get(reverse("shop:product_detail", args=[999]))
        assert response.status_code == 404


@pytest.mark.django_db
class TestFragmentCache:
    """Кеш фрагментів."""

    def test_detail_fragment_saved(self, client, product: Product) -> None:
        """Фрагмент товару."""
        # Generated with AI, reviewed and modified
        client.get(reverse("shop:product_detail", args=[product.pk]))
        key = make_template_fragment_key("product_info", [product.pk, "uk"])
        assert "Кобзар" in cache.get(key)

    def test_list_fragment_cleared(self, client, product: Product) -> None:
        """Зміна картки."""
        # Generated with AI, reviewed and modified
        client.get(reverse("shop:product_list"))
        key = make_template_fragment_key("product_card", [product.pk, "uk"])
        assert cache.get(key) is not None
        product.name = "Гайдамаки"
        product.save()
        assert cache.get(key) is None
        response = client.get(reverse("shop:product_list"))
        assert "Гайдамаки" in response.content.decode()


@pytest.mark.django_db
class TestViewCache:
    """Кеш сторінок."""

    def test_async_list_cached(
        self, client, product: Product, django_assert_num_queries
    ) -> None:
        """Кеш списку."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:product_list_api")
        client.get(url)
        with django_assert_num_queries(0):
            response = client.get(url)
        assert response.json()["count"] == 1

    def test_new_product_clears_list(self, client, product: Product) -> None:
        """Новий товар."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:product_list_api")
        assert client.get(url).json()["count"] == 1
        ProductFactory()
        assert client.get(url).json()["count"] == 2

    def test_stats_cleared(self, client, product: Product) -> None:
        """Статистика."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:shop_stats_api")
        assert Decimal(client.get(url).json()["total_stock"]) == 5
        set_stock(product, 1)
        assert Decimal(client.get(url).json()["total_stock"]) == 1

    def test_drf_list_cleared(self, client, product: Product) -> None:
        """Список API."""
        # Generated with AI, reviewed and modified
        url = reverse("product-list")
        assert client.get(url).json()["count"] == 1
        product.delete()
        assert client.get(url).json()["count"] == 0


@pytest.mark.django_db
class TestSentryDebug:
    """Тест Sentry."""

    def test_anonymous_404(self, client) -> None:
        """Гість."""
        # Generated with AI, reviewed and modified
        response = client.get(reverse("shop:sentry_debug"))
        assert response.status_code == 404

    def test_staff_error(self, client, admin_user) -> None:
        """Помилка."""
        # Generated with AI, reviewed and modified
        client.force_login(admin_user)
        with pytest.raises(ZeroDivisionError):
            client.get(reverse("shop:sentry_debug"))
