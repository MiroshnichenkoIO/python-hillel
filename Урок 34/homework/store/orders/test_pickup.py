from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

import pytest
from django.contrib.auth.models import Permission
from django.core import mail
from django.db import connection
from django.urls import reverse
from rest_framework.test import APIClient

from orders.models import Order
from orders.services import pay_at_pos, pay_order
from sales.models import Sale
from sales.services import SaleError
from shop.models import Product, Stock, Warehouse
from shop.services import get_online_warehouse
from shop.tests.factories import ProductFactory, UserFactory, get_stock

URL = "/api/pos/orders/"
BUYER = {"first_name": "Іван", "last_name": "Котик", "email": "i@test.ua"}


@pytest.fixture
def shop(db) -> Warehouse:
    """Магазин у Львові."""
    return Warehouse.objects.create(
        code="002",
        name="Магазин Львів",
        city="Львів",
        price_type=get_online_warehouse().price_type,
    )


@pytest.fixture
def product(shop: Warehouse) -> Product:
    """Ліхтар."""
    product = ProductFactory(name="Ліхтар", price="100.00", stock=5)
    Stock.objects.create(product=product, warehouse=shop, quantity=3)
    return product


@pytest.fixture
def cashier(db) -> APIClient:
    """Касир."""
    user = UserFactory()
    user.user_permissions.add(Permission.objects.get(codename="add_sale"))
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def order(shop: Warehouse, product: Product) -> Order:
    """Два ліхтарі."""
    order = Order.objects.create(pickup=shop, **BUYER)
    order.items.create(product=product, price="100.00", quantity=2)
    return order


@pytest.fixture
def pay(cashier: APIClient, order: Order) -> Callable:
    """Оплата на касі."""

    def send(amount: int = 200, key: str | None = None):
        """Запит."""
        data = {
            "key": key or str(uuid4()),
            "payments": [{"method": "cash", "amount": amount}],
        }
        url = f"{URL}{order.pk}/pay/?warehouse={order.pickup_id}"
        return cashier.post(url, data, format="json")

    return send


def get_left(product: Product, shop: Warehouse) -> int:
    """Залишок магазину."""
    return product.stocks.get(warehouse=shop).quantity


class TestCreate:
    """Оформлення."""

    @pytest.fixture(autouse=True)
    def fill_cart(self, client, product) -> None:
        """Кошик."""
        url = reverse("cart:cart_add", args=[product.pk])
        client.post(url, {"quantity": 2})

    def create(self, client, **data):
        """Замовити."""
        url = reverse("orders:order_create")
        return client.post(
            url, {**BUYER, "payment": "card", **data}, follow=True
        )

    def test_pickup(self, client, shop) -> None:
        """Самовивіз без адреси."""
        response = self.create(client, pickup=shop.pk)
        assert Order.objects.get().pickup == shop
        assert "Назвіть касиру номер" in response.content.decode()
        assert "самовивіз, Магазин Львів" in mail.outbox[0].body

    def test_delivery_without_address(self, client) -> None:
        """Доставка без адреси."""
        response = self.create(client)
        assert "Вкажіть для доставки" in response.content.decode()
        assert not Order.objects.exists()

    def test_not_in_shop(self, client, shop) -> None:
        """У магазині немає."""
        Stock.objects.filter(warehouse=shop).update(quantity=1)
        response = self.create(client, pickup=shop.pk)
        assert "Недостатньо на складі: Ліхтар" in response.content.decode()
        assert not Order.objects.exists()

    def test_not_shop(self, client) -> None:
        """Склад без міста."""
        self.create(client, pickup=get_online_warehouse().pk)
        assert not Order.objects.exists()


class TestList:
    """Список каси."""

    def test_only_own_shop(self, cashier, order, shop) -> None:
        """Свій магазин."""
        Order.objects.create(city="Київ", address="Хрещатик, 1", **BUYER)
        data = cashier.get(URL, {"warehouse": shop.pk}).data
        assert [row["id"] for row in data] == [order.pk]
        assert data[0]["total"] == "200.00"
        other = get_online_warehouse()
        assert cashier.get(URL, {"warehouse": other.pk}).data == []

    def test_buyer(self, order, shop) -> None:
        """Покупцю не можна."""
        client = APIClient()
        client.force_authenticate(UserFactory())
        assert client.get(URL, {"warehouse": shop.pk}).status_code == 403


class TestPay:
    """Оплата на касі."""

    def test_pay(self, cashier, pay, order, product, shop) -> None:
        """Чек і видача."""
        response = pay()
        assert response.status_code == 201
        assert response.data["order"] == order.pk
        order.refresh_from_db()
        assert order.paid and order.issued_at
        assert order.sale.channel == "pos"
        assert get_left(product, shop) == 1
        assert get_stock(product) == 5
        assert cashier.get(URL, {"warehouse": shop.pk}).data == []

    def test_same_key_twice(self, pay, product, shop) -> None:
        """Подвійне натискання."""
        key = str(uuid4())
        assert pay(key=key).status_code == 201
        assert pay(key=key).status_code == 200
        assert pay().status_code == 400
        assert get_left(product, shop) == 1

    def test_wrong_total(self, pay, order) -> None:
        """Не та сума."""
        assert pay(150).status_code == 400
        order.refresh_from_db()
        assert not order.paid and not order.issued_at

    def test_site_price(self, pay, product) -> None:
        """Ціна з замовлення."""
        product.prices.update(price="130.00")
        assert pay().data["total"] == "200.00"

    def test_no_stock(self, pay, order, shop) -> None:
        """Товар продали."""
        Stock.objects.filter(warehouse=shop).update(quantity=0)
        response = pay()
        assert "Ліхтар" in response.data["detail"]
        order.refresh_from_db()
        assert not order.paid

    def test_paid_twice(self, pay, order) -> None:
        """Каса і сайт."""
        pay()
        pay_order(order.pk)
        order.refresh_from_db()
        assert order.problem
        assert Sale.objects.count() == 1


class TestIssue:
    """Видача оплаченого."""

    def test_issue(self, cashier, pay, order, product, shop) -> None:
        """Без другого чека."""
        url = f"{URL}{order.pk}/issue/?warehouse={shop.pk}"
        assert cashier.post(url).status_code == 400
        pay_order(order.pk)
        assert get_left(product, shop) == 1
        assert pay().status_code == 400
        assert cashier.post(url).data["issued_at"]
        assert cashier.post(url).status_code == 400
        assert Sale.objects.get().channel == "online"

    def test_problem(self, cashier, order, shop) -> None:
        """Проблемне."""
        Stock.objects.filter(warehouse=shop).update(quantity=0)
        pay_order(order.pk)
        url = f"{URL}{order.pk}/issue/?warehouse={shop.pk}"
        response = cashier.post(url)
        assert "менеджера" in response.data["detail"]


class TestOtherShop:
    """Чужий магазин."""

    def test_pay(self, cashier, order) -> None:
        """Оплата не своєю касою."""
        site = get_online_warehouse()
        url = f"{URL}{order.pk}/pay/?warehouse={site.pk}"
        payments = [{"method": "cash", "amount": 200}]
        data = {"key": str(uuid4()), "payments": payments}
        assert cashier.post(url, data, format="json").status_code == 404
        assert not Sale.objects.exists()

    def test_issue(self, cashier, order) -> None:
        """Видача не своєю касою."""
        pay_order(order.pk)
        site = get_online_warehouse()
        url = f"{URL}{order.pk}/issue/?warehouse={site.pk}"
        assert cashier.post(url).status_code == 404
        order.refresh_from_db()
        assert order.issued_at is None


@pytest.mark.skipif(connection.vendor == "sqlite", reason="PostgreSQL")
@pytest.mark.django_db(transaction=True)
def test_two_cashiers(order: Order) -> None:
    """Два касири одночасно."""

    def try_pay(user) -> bool:
        """Спроба."""
        payment = {"method": "cash", "amount": Decimal("200")}
        data = {"key": uuid4(), "payments": [payment]}
        try:
            return pay_at_pos(order, data, user)[1]
        except SaleError:
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(try_pay, [UserFactory(), UserFactory()]))
    assert sorted(results) == [False, True]
    assert Sale.objects.count() == 1
