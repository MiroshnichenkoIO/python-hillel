from decimal import Decimal

import pytest
from django.contrib.auth.models import Permission
from django.db import IntegrityError
from django.urls import reverse

from shop.models import Barcode, Price, PriceType, Product, Stock, Warehouse
from shop.services import (
    OutOfStockError,
    get_online_warehouse,
    return_stock,
    write_off,
)
from shop.tests.factories import CategoryFactory, ProductFactory, get_stock


@pytest.mark.django_db
class TestPrices:
    """Ціни і залишки."""

    def test_only_online_price(self, product: Product) -> None:
        """Лише ціна сайту."""
        wholesale = PriceType.objects.create(name="Оптова")
        Price.objects.create(product=product, price_type=wholesale, price=70)
        result = Product.objects.online().get(pk=product.pk)
        assert result.price == Decimal("100.00")

    def test_only_online_stock(self, product: Product) -> None:
        """Лише склад сайту."""
        lviv = Warehouse.objects.create(
            code="lviv",
            name="Львів",
            price_type=get_online_warehouse().price_type,
        )
        Stock.objects.create(product=product, warehouse=lviv, quantity=50)
        assert get_stock(product) == 5

    def test_same_price_type_no_duplicates(self, product: Product) -> None:
        """Без дублів."""
        Warehouse.objects.create(
            code="lviv",
            name="Львів",
            price_type=get_online_warehouse().price_type,
        )
        assert Product.objects.online().count() == 1

    def test_hidden_products(self, client) -> None:
        """Приховані."""
        ProductFactory(active=False)
        Product.objects.create(name="Без ціни", category=CategoryFactory())
        assert client.get("/api/products/").json()["count"] == 0

    def test_one_online_warehouse(self) -> None:
        """Один склад сайту."""
        warehouse = get_online_warehouse()
        with pytest.raises(IntegrityError):
            Warehouse.objects.create(
                code="second",
                name="Другий",
                price_type=warehouse.price_type,
                is_online=True,
            )

    def test_str(self, product: Product) -> None:
        """Назви."""
        barcode = Barcode.objects.create(product=product, code="200001")
        assert str(barcode) == "200001"
        assert str(get_online_warehouse()) == "Склад сайту"
        assert str(get_online_warehouse().price_type) == "Роздрібна"
        assert str(product.prices.get()) == "Кобзар: 100.00"
        assert str(product.stocks.get()) == "Кобзар: 5.000"


@pytest.mark.django_db
class TestStock:
    """Списання."""

    def test_write_off(self, product: Product) -> None:
        """Списати."""
        write_off(product, get_online_warehouse(), Decimal("1.500"))
        assert get_stock(product) == Decimal("3.500")

    def test_not_enough(self, product: Product) -> None:
        """Не вистачає."""
        with pytest.raises(OutOfStockError):
            write_off(product, get_online_warehouse(), 6)
        assert get_stock(product) == 5

    def test_return(self, product: Product) -> None:
        """Повернути."""
        product.stocks.all().delete()
        return_stock(product, get_online_warehouse(), 2)
        assert get_stock(product) == 2


@pytest.mark.django_db
class TestSearch:
    """Пошук."""

    @pytest.mark.parametrize("query", ["кобз", "kob-01", "2000001"])
    def test_site(self, client, query: str) -> None:
        """Сайт."""
        product = ProductFactory(name="кобзар", sku="KOB-01")
        Barcode.objects.create(product=product, code="2000001")
        Barcode.objects.create(product=product, code="2000002")
        ProductFactory(name="Енеїда")
        response = client.get(reverse("shop:product_list"), {"q": query})
        assert list(response.context["page_obj"]) == [product]

    def test_api_barcode(self, client, product: Product) -> None:
        """API."""
        Barcode.objects.create(product=product, code="2000001")
        ProductFactory()
        response = client.get("/api/products/", {"barcode": "2000001"})
        assert response.json()["count"] == 1


@pytest.mark.django_db
class TestProductForm:
    """Форма товару."""

    @pytest.fixture
    def manager_client(self, user_client):
        """Менеджер."""
        user_client.user.user_permissions.set(
            Permission.objects.filter(
                codename__in=["add_product", "change_product"]
            )
        )
        return user_client

    def form_data(self, **kwargs) -> dict:
        """Дані форми."""
        data = {
            "name": "Ручка",
            "category": CategoryFactory().pk,
            "unit": "шт",
            "vat_rate": "20",
            "price": "15.50",
            "stock": "10",
        }
        return {**data, **kwargs}

    def test_create(self, manager_client) -> None:
        """Створити."""
        manager_client.post(reverse("shop:product_create"), self.form_data())
        product = Product.objects.online().get(name="Ручка")
        assert product.price == Decimal("15.50")
        assert product.stock == 10

    def test_update(self, manager_client, product: Product) -> None:
        """Змінити."""
        url = reverse("shop:product_update", args=[product.pk])
        form = manager_client.get(url).context["form"]
        assert form.initial["price"] == Decimal("100.00")
        manager_client.post(url, self.form_data(price="99"))
        product = Product.objects.online().get(pk=product.pk)
        assert product.price == Decimal("99.00")

    def test_admin_list(self, admin_client, product: Product) -> None:
        """Адмінка."""
        response = admin_client.get(reverse("admin:shop_product_changelist"))
        assert "Кобзар" in response.content.decode()
