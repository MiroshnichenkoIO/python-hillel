from unittest.mock import Mock
from uuid import uuid4

import pytest
import requests
from celery.exceptions import Retry

from clients import fiscal
from orders.models import Order
from orders.services import pay_order
from sales.models import Sale
from sales.receipts import get_receipt_data, register_sale
from sales.tasks import send_receipt, send_waiting_receipts

from .test_sales import refund, sell

SHIFT_URL = "/api/pos/shift/"
DONE = {
    "status": "done",
    "message": "",
    "fiscal_number": "TEST-1",
    "url": "https://example.com/1",
}


class FakeFiscal:
    """Сервіс чеків у пам'яті."""

    def __init__(self) -> None:
        """Відповіді."""
        self.calls = []
        self.answers = {"token/": (200, {"access": "abc"})}

    def request(self, method: str, url: str, **kwargs) -> Mock:
        """Відповідь за адресою."""
        path = url.removeprefix("http://fiscal/api/")
        self.calls.append((path, kwargs["json"]))
        answer = self.answers.get(path)
        if answer is None:
            raise requests.ConnectionError("немає зв'язку")
        return Mock(status_code=answer[0], json=lambda: answer[1])


@pytest.fixture
def service(settings, monkeypatch) -> FakeFiscal:
    """Сервіс чеків."""
    settings.FISCAL_URL = "http://fiscal"
    fake = FakeFiscal()
    monkeypatch.setattr(requests, "request", fake.request)
    return fake


class TestReceipt:
    """Чек."""

    def test_data(self, cashier, make_data, product) -> None:
        """Дані чека."""
        sell(cashier, make_data(2))
        sale = Sale.objects.get()
        data = get_receipt_data(sale)
        assert data["key"] == str(sale.key)
        assert data["register"] == sale.warehouse.code
        assert data["cashier"] == cashier.user.username
        assert data["lines"][0]["quantity"] == "2.000"
        assert data["payments"] == [{"method": "cash", "amount": "200.00"}]

    def test_sent_after_sale(
        self, cashier, make_data, service, django_capture_on_commit_callbacks
    ) -> None:
        """Чек після продажу."""
        service.answers["receipts/"] = (200, DONE)
        with django_capture_on_commit_callbacks(execute=True):
            sale = sell(cashier, make_data())
        data = cashier.get(f"/api/pos/sales/{sale['id']}/").data
        assert data["fiscal_status"] == "done"
        assert data["fiscal_number"] == "TEST-1"

    def test_service_down(self, cashier, make_data, service) -> None:
        """Чек дочекався."""
        sale = sell(cashier, make_data())
        sell(cashier, make_data())
        assert send_receipt(sale["id"]) == "waiting"
        assert send_waiting_receipts() == 0
        service.answers["receipts/"] = (200, DONE)
        assert send_waiting_receipts() == 2
        assert Sale.objects.filter(fiscal_status="done").count() == 2
        assert send_waiting_receipts() == 0

    def test_not_configured(self, cashier, make_data) -> None:
        """Без адреси сервісу."""
        sale = sell(cashier, make_data())
        assert send_receipt(sale["id"]) == "waiting"

    def test_still_waiting(self, cashier, make_data, service) -> None:
        """Чек ще в черзі."""
        service.answers["receipts/"] = (200, {**DONE, "status": "waiting"})
        sale = sell(cashier, make_data())
        with pytest.raises(Retry):
            send_receipt(sale["id"])

    def test_done_once(self, cashier, make_data, service) -> None:
        """Готовий не надсилаємо."""
        service.answers["receipts/"] = (200, DONE)
        sale = sell(cashier, make_data())
        register_sale(sale["id"])
        calls = len(service.calls)
        assert register_sale(sale["id"]) == "done"
        assert len(service.calls) == calls

    def test_rejected(self, cashier, make_data, service) -> None:
        """Відмова і виправлення."""
        service.answers["receipts/"] = (400, {"register": ["немає каси"]})
        sale = sell(cashier, make_data())
        assert register_sale(sale["id"]) == "error"
        assert Sale.objects.get().fiscal_status == "error"
        service.answers["receipts/"] = (200, DONE)
        send_waiting_receipts()
        assert Sale.objects.get().fiscal_status == "done"

    def test_errors_last(self, cashier, make_data, service) -> None:
        """Спершу ті, що чекають."""
        first = sell(cashier, make_data())
        second = sell(cashier, make_data())
        Sale.objects.filter(pk=first["id"]).update(fiscal_status="error")
        service.answers["receipts/"] = (200, DONE)
        service.calls.clear()
        assert send_waiting_receipts() == 2
        keys = [
            data["key"] for path, data in service.calls if path == "receipts/"
        ]
        order = [
            str(Sale.objects.get(pk=sale["id"]).key)
            for sale in (second, first)
        ]
        assert keys == order

    def test_refund_after_sale(self, senior, make_data, service) -> None:
        """Повернення після продажу."""
        service.answers["receipts/"] = (200, DONE)
        sale = sell(senior, make_data())
        back = refund(senior, sale, "1").data
        assert register_sale(back["id"]) == "waiting"
        assert service.calls == []
        assert send_waiting_receipts() == 2
        assert service.calls[-1][1]["original"] == service.calls[1][1]["key"]

    def test_site(self, product, service, mailoutbox) -> None:
        """Продаж на сайті."""
        order = Order.objects.create(
            first_name="Олена", last_name="Коваль", email="a@example.com"
        )
        order.items.create(product=product, price=100, quantity=1)
        pay_order(order.pk)
        data = get_receipt_data(Sale.objects.get())
        assert data["register"] == "site"
        assert data["cashier"] == ""
        assert data["payments"][0]["method"] == "online"

        service.answers["receipts/"] = (200, DONE)
        send_waiting_receipts()
        send_waiting_receipts()
        assert len(mailoutbox) == 1
        assert mailoutbox[0].to == ["a@example.com"]
        assert "TEST-1" in mailoutbox[0].body


class TestClient:
    """Клієнт."""

    def test_token_cached(self, service) -> None:
        """Один вхід."""
        service.answers["registers/001/"] = (200, {"shift": None})
        fiscal.get_register("001")
        fiscal.get_register("001")
        paths = [path for path, data in service.calls]
        assert paths.count("token/") == 1

    def test_old_token(self, service) -> None:
        """Токен застарів."""
        service.answers["registers/001/"] = (401, {})
        with pytest.raises(fiscal.FiscalUnavailable):
            fiscal.get_register("001")
        service.answers["registers/001/"] = (200, {"shift": None})
        assert fiscal.get_register("001") == {"shift": None}
        paths = [path for path, data in service.calls]
        assert paths.count("token/") == 2

    def test_server_error(self, service) -> None:
        """Помилка 500."""
        service.answers["registers/001/"] = (500, {})
        with pytest.raises(fiscal.FiscalUnavailable):
            fiscal.get_register("001")


class TestShift:
    """Зміна."""

    @pytest.fixture
    def query(self, warehouse) -> dict:
        """Магазин."""
        return {"warehouse": warehouse.pk}

    def set_shift(self, service, warehouse, cashier: str) -> None:
        """Відкрита зміна."""
        path = f"registers/{warehouse.code}/"
        service.answers[path] = (200, {"shift": {"cashier": cashier}})
        service.answers[f"{path}close/"] = (200, {"id": 1})

    def test_open(self, cashier, query, warehouse, service) -> None:
        """Відкрити."""
        path = f"registers/{warehouse.code}/open/"
        service.answers[path] = (200, {"id": 1})
        response = cashier.post(f"{SHIFT_URL}open/", query)
        assert response.data == {"id": 1}
        assert service.calls[-1][1] == {"cashier": cashier.user.username}

    def test_show(self, cashier, query, warehouse, service) -> None:
        """Чия зміна."""
        self.set_shift(service, warehouse, "olena")
        data = cashier.get(SHIFT_URL, query).data
        assert data["shift"]["cashier"] == "olena"

    def test_service_down(self, cashier, query, service) -> None:
        """Немає зв'язку."""
        response = cashier.get(SHIFT_URL, query)
        assert response.status_code == 503

    def test_cash(self, cashier, query, warehouse, service) -> None:
        """Внесення готівки."""
        path = f"registers/{warehouse.code}/cash/"
        service.answers[path] = (200, {"id": 1})
        data = {**query, "key": str(uuid4()), "kind": "in", "amount": "100"}
        response = cashier.post(f"{SHIFT_URL}cash/", data)
        assert response.status_code == 200
        sent = service.calls[-1][1]
        assert sent["cashier"] == cashier.user.username
        assert sent["amount"] == "100.00"
        data["amount"] = "0"
        assert cashier.post(f"{SHIFT_URL}cash/", data).status_code == 400

    def test_close_own(self, cashier, query, warehouse, service) -> None:
        """Своя зміна."""
        self.set_shift(service, warehouse, cashier.user.username)
        response = cashier.post(f"{SHIFT_URL}close/", query)
        assert response.status_code == 200

    def test_close_other(
        self, cashier, senior, query, warehouse, service
    ) -> None:
        """Чужа зміна."""
        self.set_shift(service, warehouse, "olena")
        response = cashier.post(f"{SHIFT_URL}close/", query)
        assert response.status_code == 400
        assert "olena" in response.data["detail"]
        response = senior.post(f"{SHIFT_URL}close/", query)
        assert response.status_code == 200

    def test_close_with_waiting(
        self, cashier, query, warehouse, service, make_data
    ) -> None:
        """Чек ще в черзі."""
        self.set_shift(service, warehouse, cashier.user.username)
        sell(cashier, make_data())
        response = cashier.post(f"{SHIFT_URL}close/", query)
        assert response.status_code == 400

    def test_buyer(self, client, query) -> None:
        """Гостю не можна."""
        assert client.get(SHIFT_URL, query).status_code == 401
