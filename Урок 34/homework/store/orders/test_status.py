import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from orders.models import Order
from orders.services import (
    cancel_order,
    issue_order,
    pay_order,
    send_by_courier,
)
from sales.models import Sale
from sales.receipts import get_receipt_data
from sales.services import SaleError
from shop.models import Product
from shop.services import get_online_warehouse
from shop.tests.factories import ProductFactory, UserFactory, get_stock

ADDRESS = {"city": "Київ", "address": "Хрещатик, 1"}
BUYER = {"first_name": "Іван", "last_name": "Котик", "email": "i@test.ua"}
ADMIN_URL = "/admin/orders/order/"


@pytest.fixture
def product(db) -> Product:
    """Ліхтар."""
    return ProductFactory(name="Ліхтар", price="100.00", stock=5)


@pytest.fixture
def order(product: Product) -> Order:
    """Доставка двох ліхтарів."""
    order = Order.objects.create(user=UserFactory(), **ADDRESS, **BUYER)
    order.items.create(product=product, price="100.00", quantity=2)
    return order


class TestCourier:
    """Доставка."""

    def test_way(self, order) -> None:
        """Оплата, кур'єр, видача."""
        with pytest.raises(SaleError, match="ще не оплачено"):
            send_by_courier(order)
        pay_order(order.pk)
        with pytest.raises(SaleError, match="Спочатку"):
            issue_order(order)
        send_by_courier(order)
        with pytest.raises(SaleError, match="вже в кур"):
            send_by_courier(order)
        order = issue_order(order)
        assert order.status == Order.Status.DONE
        assert order.issued_at
        with pytest.raises(SaleError, match="вже видано"):
            send_by_courier(order)

    def test_pickup(self, order) -> None:
        """Самовивіз без кур'єра."""
        Order.objects.update(pickup=get_online_warehouse())
        pay_order(order.pk)
        with pytest.raises(SaleError, match="самовивіз"):
            send_by_courier(order)

    def test_cash(self, client, product) -> None:
        """Кур'єру не готівкою."""
        client.post(
            reverse("cart:cart_add", args=[product.pk]), {"quantity": 1}
        )
        data = {**BUYER, **ADDRESS, "payment": "cash"}
        response = client.post(reverse("orders:order_create"), data)
        assert "везе лише оплачене" in response.content.decode()
        assert not Order.objects.exists()


class TestCancel:
    """Скасування."""

    def test_new(self, order) -> None:
        """Не оплачене."""
        order = cancel_order(order)
        assert order.status == Order.Status.CANCELED
        assert not order.problem
        with pytest.raises(SaleError, match="лише до"):
            cancel_order(order)
        with pytest.raises(SaleError, match="скасовано"):
            issue_order(order)

    def test_paid(self, order, product) -> None:
        """Оплачене: товар і чек повернення."""
        pay_order(order.pk)
        assert get_stock(product) == 3
        assert cancel_order(order).problem
        assert get_stock(product) == 5
        refund = Sale.objects.get(kind="refund")
        assert refund.original.order == order
        assert refund.total == 200
        data = get_receipt_data(refund)
        assert data["register"] == "site"
        assert data["payments"] == [{"method": "online", "amount": "200.00"}]

    def test_sent(self, order) -> None:
        """Уже в кур'єра."""
        pay_order(order.pk)
        send_by_courier(order)
        with pytest.raises(SaleError):
            cancel_order(order)

    def test_paid_after_cancel(self, order) -> None:
        """Оплата запізнилась."""
        cancel_order(order)
        pay_order(order.pk)
        order.refresh_from_db()
        assert order.status == Order.Status.CANCELED
        assert order.paid and order.problem
        assert not Sale.objects.exists()


class TestBuyer:
    """Сторінки покупця."""

    def test_list(self, client, order) -> None:
        """Лише свої."""
        url = reverse("orders:order_list")
        assert client.get(url).status_code == 302
        client.force_login(order.user)
        assert str(order) in client.get(url).content.decode()
        client.force_login(UserFactory())
        assert "Замовлень ще немає" in client.get(url).content.decode()

    def test_cancel(self, client, order) -> None:
        """Кнопка «Скасувати»."""
        url = reverse("orders:order_cancel", args=[order.pk])
        client.force_login(UserFactory())
        assert client.post(url).status_code == 404
        client.force_login(order.user)
        response = client.post(url, follow=True)
        assert "скасоване" in response.content.decode()
        response = client.post(url)
        messages = [
            str(message) for message in get_messages(response.wsgi_request)
        ]
        assert "лише до" in messages[-1]

    def test_cancel_paid(self, client, order) -> None:
        """Оплачене скасовує менеджер."""
        pay_order(order.pk)
        client.force_login(order.user)
        client.post(reverse("orders:order_cancel", args=[order.pk]))
        order.refresh_from_db()
        assert order.status == Order.Status.PAID


def test_admin(admin_client, order) -> None:
    """Дії в адмінці."""

    def run(action: str) -> str:
        """Виконати дію."""
        data = {"action": action, "_selected_action": [order.pk]}
        response = admin_client.post(ADMIN_URL, data, follow=True)
        order.refresh_from_db()
        return response.content.decode()

    assert "ще не оплачено" in run("send")
    run("mark_paid")
    assert order.status == Order.Status.PAID
    assert "Поверніть гроші" in run("cancel")
    assert order.problem
    run("return_money")
    assert not order.problem
    run("mark_paid")
    assert not order.problem


def test_admin_deliver(admin_client, order) -> None:
    """Кур'єр доставив."""
    pay_order(order.pk)
    for action in ("send", "deliver"):
        data = {"action": action, "_selected_action": [order.pk]}
        admin_client.post(ADMIN_URL, data)
    order.refresh_from_db()
    assert order.status == Order.Status.DONE
