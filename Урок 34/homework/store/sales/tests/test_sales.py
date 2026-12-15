from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.db import connection
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from sales.models import Sale, SaleLine, SalePayment
from sales.services import sell_at_pos
from shop.models import Barcode, PriceType, Stock, Warehouse
from shop.services import OutOfStockError
from shop.tests.factories import ProductFactory, UserFactory, get_stock

URL = "/api/pos/sales/"
PRODUCTS_URL = "/api/pos/products/"


def sell(client: APIClient, data: dict) -> dict:
    """Продати."""
    response = client.post(URL, data, format="json")
    assert response.status_code == 201, response.data
    return response.data


def refund(client: APIClient, sale: dict, quantity: str, **changes):
    """Повернути."""
    data = {
        "key": str(uuid4()),
        "method": "cash",
        "lines": [{"line": sale["lines"][0]["id"], "quantity": quantity}],
        **changes,
    }
    return client.post(f"{URL}{sale['id']}/refund/", data, format="json")


class TestSell:
    """Продаж."""

    def test_sell(self, cashier, make_data, product) -> None:
        """Чек і залишок."""
        sale = sell(cashier, make_data(2))
        assert sale["total"] == "200.00"
        assert sale["cashier"] == cashier.user.username
        assert sale["lines"][0]["name"] == "Ліхтар"
        assert get_stock(product) == 3

    def test_same_key_twice(self, cashier, make_data, product) -> None:
        """Подвійне натискання."""
        data = make_data()
        first = sell(cashier, data)
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 200
        assert response.data["id"] == first["id"]
        assert Sale.objects.count() == 1
        assert get_stock(product) == 4

    def test_last_item(self, cashier, senior, make_data, product) -> None:
        """Остання одиниця."""
        sell(cashier, make_data(5))
        response = senior.post(URL, make_data(1), format="json")
        assert response.status_code == 400
        assert "Ліхтар" in response.data["detail"]
        assert Sale.objects.count() == 1
        assert get_stock(product) == 0

    def test_mixed_payment(self, cashier, make_data) -> None:
        """Готівка і картка."""
        payments = [
            {"method": "cash", "amount": "50.00"},
            {"method": "card", "amount": "150.00"},
        ]
        sale = sell(cashier, make_data(2, payments=payments))
        assert len(sale["payments"]) == 2

    def test_wrong_total(self, cashier, make_data, product) -> None:
        """Ціна змінилась."""
        payments = [{"method": "cash", "amount": "90.00"}]
        data = make_data(payments=payments)
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 400
        assert "100.00" in response.data["detail"]
        assert not Sale.objects.exists()
        assert get_stock(product) == 5

    def test_hidden_product(self, cashier, make_data, product) -> None:
        """Знятий з продажу."""
        product.active = False
        product.save()
        response = cashier.post(URL, make_data(), format="json")
        assert response.status_code == 400

    @pytest.mark.parametrize(
        "changes",
        [
            {"lines": []},
            {"payments": []},
            {"payments": [{"method": "online", "amount": "100.00"}]},
        ],
    )
    def test_bad_data(self, cashier, make_data, changes: dict) -> None:
        """Погані дані."""
        data = make_data(**changes)
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 400

    def test_fraction(self, cashier, make_data) -> None:
        """Пів ліхтаря."""
        response = cashier.post(URL, make_data(0.5), format="json")
        assert response.status_code == 400

    def test_weight(self, cashier, make_data) -> None:
        """Ваговий товар."""
        sugar = ProductFactory(is_weight=True, price="33.33", stock=2)
        data = make_data(
            lines=[{"product": sugar.pk, "quantity": "0.555"}],
            payments=[{"method": "card", "amount": "18.50"}],
        )
        assert sell(cashier, data)["lines"][0]["cost"] == "18.50"
        assert get_stock(sugar) == Decimal("1.445")

    def test_service(self, cashier, make_data) -> None:
        """Послуга без залишку."""
        service = ProductFactory(is_service=True, price="100.00", stock=0)
        lines = [{"product": service.pk, "quantity": 1}]
        sell(cashier, make_data(lines=lines))
        assert get_stock(service) == 0


@pytest.mark.skipif(connection.vendor == "sqlite", reason="PostgreSQL")
@pytest.mark.django_db(transaction=True)
def test_two_cashiers(product, warehouse) -> None:
    """Два касири одночасно."""
    Stock.objects.update(quantity=1)
    cashiers = [UserFactory(), UserFactory()]

    def try_sell(user) -> bool:
        """Спроба."""
        data = {
            "key": uuid4(),
            "warehouse": warehouse,
            "lines": [{"product": product, "quantity": Decimal("1")}],
            "payments": [{"method": "cash", "amount": Decimal("100")}],
        }
        try:
            return sell_at_pos(data, user)[1]
        except OutOfStockError:
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(try_sell, cashiers))
    assert sorted(results) == [False, True]
    assert get_stock(product) == 0


class TestRefund:
    """Повернення."""

    def test_partial(self, senior, make_data, product) -> None:
        """Частинами."""
        sale = sell(senior, make_data(3))
        response = refund(senior, sale, "2")
        assert response.status_code == 201
        assert response.data["kind"] == "refund"
        assert response.data["total"] == "200.00"
        assert get_stock(product) == 4

        data = senior.get(f"{URL}{sale['id']}/").data
        assert data["lines"][0]["left"] == "1.000"
        assert refund(senior, sale, "2").status_code == 400
        assert refund(senior, sale, "1").status_code == 201
        assert get_stock(product) == 5

    def test_same_key_twice(self, senior, make_data, product) -> None:
        """Подвійне натискання."""
        sale = sell(senior, make_data(3))
        key = str(uuid4())
        assert refund(senior, sale, "1", key=key).status_code == 201
        assert refund(senior, sale, "1", key=key).status_code == 200
        assert get_stock(product) == 3

    def test_refund_of_refund(self, senior, make_data) -> None:
        """Не повернення повернення."""
        sale = sell(senior, make_data())
        data = refund(senior, sale, "1").data
        assert refund(senior, data, "1").status_code == 400

    def test_other_line(self, senior, make_data) -> None:
        """Рядок іншого чека."""
        first = sell(senior, make_data())
        second = sell(senior, make_data())
        response = refund(senior, {**first, "lines": second["lines"]}, "1")
        assert response.status_code == 400

    def test_duplicate_lines(self, senior, make_data) -> None:
        """Рядок двічі."""
        sale = sell(senior, make_data())
        line = {"line": sale["lines"][0]["id"], "quantity": "1"}
        response = refund(senior, sale, "1", lines=[line, line])
        assert response.status_code == 400

    def test_cashier_forbidden(self, cashier, make_data) -> None:
        """Касир не може."""
        sale = sell(cashier, make_data())
        assert refund(cashier, sale, "1").status_code == 403


class TestJournal:
    """Журнал."""

    def test_own_or_all(self, cashier, senior, make_data) -> None:
        """Свої або всі."""
        own = sell(cashier, make_data())
        other = sell(senior, make_data())
        assert [sale["id"] for sale in cashier.get(URL).data] == [own["id"]]
        assert len(senior.get(URL).data) == 2
        response = cashier.get(f"{URL}{other['id']}/")
        assert response.status_code == 404

    def test_only_today(self, cashier, make_data) -> None:
        """Лише сьогодні."""
        sale = sell(cashier, make_data())
        Sale.objects.update(created_at=timezone.now() - timedelta(days=2))
        assert cashier.get(URL).data == []
        assert cashier.get(f"{URL}{sale['id']}/").status_code == 200

    def test_summary(self, senior, make_data) -> None:
        """Виручка."""
        sale = sell(senior, make_data(3))
        sell(senior, make_data(payments=[{"method": "card", "amount": "100"}]))
        refund(senior, sale, "1")
        data = senior.get(f"{URL}summary/").data
        assert data == {"cash": "200.00", "card": "100.00"}


class TestProducts:
    """Пошук товару."""

    def test_search(self, cashier, product, warehouse) -> None:
        """Назва."""
        ProductFactory(name="Каремат")
        query = {"warehouse": warehouse.pk, "search": "Ліхт"}
        data = cashier.get(PRODUCTS_URL, query).data
        assert [row["name"] for row in data] == ["Ліхтар"]
        assert data[0]["price"] == "100.00"
        assert data[0]["stock"] == "5.000"

    def test_barcode(self, cashier, product, warehouse) -> None:
        """Штрихкод."""
        Barcode.objects.create(product=product, code="2000000000015")
        query = {"warehouse": warehouse.pk, "barcode": "2000000000015"}
        data = cashier.get(PRODUCTS_URL, query).data
        assert [row["id"] for row in data] == [product.pk]
        query["barcode"] = "200000000001"
        assert cashier.get(PRODUCTS_URL, query).data == []

    def test_other_warehouse(self, cashier, product) -> None:
        """Ціна іншого складу."""
        price_type = PriceType.objects.create(name="Опт")
        other = Warehouse.objects.create(
            code="2", name="Львів", price_type=price_type
        )
        product.prices.create(price_type=price_type, price="80")
        data = cashier.get(PRODUCTS_URL, {"warehouse": other.pk}).data
        assert data[0]["price"] == "80.00"
        assert data[0]["stock"] == "0.000"

    def test_without_warehouse(self, cashier) -> None:
        """Без складу."""
        assert cashier.get(PRODUCTS_URL).status_code == 400

    def test_all(self, cashier, product, warehouse) -> None:
        """Увесь каталог."""
        ProductFactory.create_batch(30)
        Barcode.objects.create(product=product, code="2000000000015")
        query = {"warehouse": warehouse.pk}
        assert len(cashier.get(PRODUCTS_URL, query).data) == 30
        data = cashier.get(PRODUCTS_URL, {**query, "all": "true"}).data
        assert len(data) == 31
        lamp = next(row for row in data if row["id"] == product.pk)
        assert lamp["barcodes"] == ["2000000000015"]


class TestOffline:
    """Продаж без зв'язку."""

    def make_offline(self, make_data, quantity: int, price: str) -> dict:
        """Дані з кешу каси."""
        data = make_data(quantity, offline=True)
        data["lines"][0]["price"] = price
        return data

    def test_old_price_and_minus(self, cashier, make_data, product) -> None:
        """Ціна каси і мінус."""
        data = self.make_offline(make_data, 7, "90.00")
        data["payments"][0]["amount"] = "630.00"
        data["sold_at"] = (timezone.now() - timedelta(hours=2)).isoformat()
        sale = sell(cashier, data)
        assert sale["offline"] is True
        assert sale["total"] == "630.00"
        assert get_stock(product) == -2
        created = Sale.objects.get().created_at
        assert timezone.now() - created > timedelta(hours=1)

    def test_future_time(self, cashier, make_data) -> None:
        """Час з майбутнього."""
        data = self.make_offline(make_data, 1, "100.00")
        data["sold_at"] = (timezone.now() + timedelta(days=1)).isoformat()
        sell(cashier, data)
        assert Sale.objects.get().created_at <= timezone.now()

    def test_twice(self, cashier, make_data, product) -> None:
        """Повторна відправка."""
        data = self.make_offline(make_data, 1, "100.00")
        sell(cashier, data)
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 200
        assert get_stock(product) == 4

    def test_without_price(self, cashier, make_data) -> None:
        """Без ціни."""
        data = make_data(offline=True)
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 400

    def test_wrong_price(self, cashier, make_data, product) -> None:
        """Ціна за копійку."""
        data = self.make_offline(make_data, 10, "0.01")
        data["payments"][0]["amount"] = "0.10"
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 400
        assert not Sale.objects.exists()
        assert get_stock(product) == 5

    def test_too_old(self, cashier, make_data) -> None:
        """Давній продаж."""
        data = self.make_offline(make_data, 1, "100.00")
        data["sold_at"] = (timezone.now() - timedelta(days=8)).isoformat()
        response = cashier.post(URL, data, format="json")
        assert response.status_code == 400

    def test_online_ignores_price(self, cashier, make_data) -> None:
        """Ціна з сервера."""
        data = make_data()
        data["lines"][0]["price"] = "1.00"
        assert sell(cashier, data)["total"] == "100.00"


class TestAccess:
    """Доступ."""

    @pytest.mark.parametrize("url", [URL, PRODUCTS_URL, "/api/pos/me/"])
    def test_buyer(self, db, url: str) -> None:
        """Покупцю не можна."""
        client = APIClient()
        assert client.get(url).status_code == 401
        client.force_authenticate(UserFactory())
        assert client.get(url).status_code == 403

    def test_me(self, cashier, senior, warehouse) -> None:
        """Касир."""
        data = cashier.get("/api/pos/me/").data
        assert data["can_refund"] is False
        assert data["warehouses"][0]["name"] == warehouse.name
        assert senior.get("/api/pos/me/").data["can_refund"] is True

    def test_admin(self, admin_client, cashier, make_data) -> None:
        """Адмінка лише читає."""
        sale = sell(cashier, make_data())
        url = reverse("admin:sales_sale_change", args=[sale["id"]])
        assert "Ліхтар" in admin_client.get(url).content.decode()
        url = reverse("admin:sales_sale_delete", args=[sale["id"]])
        assert admin_client.post(url, {"post": "yes"}).status_code == 403


def test_str(cashier, make_data) -> None:
    """Назви."""
    sale = sell(cashier, make_data(2))
    assert str(Sale.objects.get()) == f"продаж №{sale['id']}"
    assert str(SaleLine.objects.get()) == "Ліхтар x 2.000"
    assert str(SalePayment.objects.get()) == "готівка: 200.00"
