from collections.abc import Callable
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from receipts.models import (
    CashOperation,
    CashRegister,
    FiscalAttempt,
    Receipt,
    ReceiptLine,
    ReceiptPayment,
    Shift,
)
from receipts.providers.base import ProviderRejected, ProviderUnavailable
from receipts.providers.fake import FakeProvider
from receipts.tasks import close_auto_shifts, register_waiting

URL = "/api/receipts/"
REGISTER_URL = "/api/registers/001/"


def send(client: APIClient, data: dict) -> dict:
    """Надіслати і перевірити."""
    response = client.post(URL, data, format="json")
    assert response.status_code == 200, response.data
    return client.post(URL, data, format="json").data


def open_shift(client: APIClient) -> dict:
    """Відкрити зміну."""
    response = client.post(f"{REGISTER_URL}open/", {"cashier": "olena"})
    assert response.status_code == 200
    return response.data


@pytest.fixture
def break_provider(monkeypatch):
    """Зламати ПРРО."""

    def make(error: Exception, method: str = "send_receipt") -> None:
        """Помилка замість відповіді."""

        def fail(*args) -> None:
            """Помилка."""
            raise error

        monkeypatch.setattr(FakeProvider, method, fail)

    return make


class TestReceipt:
    """Чек."""

    def test_done(self, store, make_data) -> None:
        """Зареєстровано."""
        open_shift(store)
        data = make_data()
        result = send(store, data)
        receipt = Receipt.objects.get()
        assert result["status"] == "done"
        assert result["fiscal_number"] == f"TEST-{receipt.pk:06}"
        assert receipt.total == 200
        assert receipt.shift == Shift.objects.get()
        assert receipt.attempts.get().success

    def test_public_page(self, client, store, make_data) -> None:
        """Чек для покупця за посиланням."""
        open_shift(store)
        result = send(store, make_data())
        receipt = Receipt.objects.get()
        path = f"/check/{receipt.key}/"
        assert result["url"] == f"http://127.0.0.1:8036{path}"
        page = client.get(path)
        assert page.status_code == 200
        assert receipt.fiscal_number in page.content.decode()

    def test_public_page_waiting(self, client, store, make_data) -> None:
        """Незареєстрований чек не видно."""
        send(store, make_data())
        receipt = Receipt.objects.get()
        assert receipt.status != "done"
        assert client.get(f"/check/{receipt.key}/").status_code == 404

    def test_same_key(self, store, make_data) -> None:
        """Повтор не створює чек."""
        open_shift(store)
        data = make_data()
        assert send(store, data) == send(store, data)
        assert Receipt.objects.count() == 1
        assert ReceiptLine.objects.count() == 1
        assert FiscalAttempt.objects.count() == 1

    def test_without_shift(self, store, make_data) -> None:
        """Чекає зміну."""
        result = send(store, make_data())
        assert result["status"] == "waiting"
        assert result["message"] == "Зміну ще не відкрито"
        assert not FiscalAttempt.objects.exists()
        open_shift(store)
        assert register_waiting() == 1
        assert Receipt.objects.get().status == "done"

    def test_provider_unavailable(
        self, store, make_data, break_provider, monkeypatch
    ) -> None:
        """ПРРО повернувся."""
        open_shift(store)
        break_provider(ProviderUnavailable("Немає відповіді"))
        assert send(store, make_data())["status"] == "waiting"
        monkeypatch.undo()
        register_waiting()
        receipt = Receipt.objects.get()
        assert receipt.status == "done"
        assert receipt.message == ""
        attempts = receipt.attempts.values_list("success", flat=True)
        assert list(attempts) == [True, False]

    def test_rejected(self, store, make_data, break_provider) -> None:
        """Відмова."""
        open_shift(store)
        break_provider(ProviderRejected("Невірна ставка"))
        result = send(store, make_data())
        assert result["status"] == "error"
        assert result["message"] == "Невірна ставка"
        assert register_waiting() == 0

    def test_refund(self, store, make_data) -> None:
        """Повернення."""
        open_shift(store)
        sale = make_data()
        send(store, sale)
        data = make_data(kind="refund", original=sale["key"])
        assert send(store, data)["status"] == "done"
        refund = Receipt.objects.get(kind="refund")
        assert str(refund.original.key) == sale["key"]

    @pytest.mark.parametrize(
        "changes",
        [
            {"register": "777"},
            {"lines": []},
            {"payments": [{"method": "cash", "amount": "1.00"}]},
            {"kind": "refund"},
        ],
    )
    def test_bad_data(self, store, make_data, changes: dict) -> None:
        """Погані дані."""
        response = store.post(URL, make_data(**changes), format="json")
        assert response.status_code == 400
        assert not Receipt.objects.exists()


class TestShift:
    """Зміна."""

    def test_open_twice(self, store, register) -> None:
        """Та сама зміна."""
        assert store.get(REGISTER_URL).data["shift"] is None
        assert open_shift(store)["id"] == open_shift(store)["id"]
        assert store.get(REGISTER_URL).data["shift"]["cashier"] == "olena"

    def test_close(self, store, make_data) -> None:
        """Z-звіт."""
        open_shift(store)
        sale = make_data(
            payments=[
                {"method": "cash", "amount": "50.00"},
                {"method": "card", "amount": "150.00"},
            ]
        )
        send(store, sale)
        line = {**sale["lines"][0], "quantity": "1.000"}
        refund = make_data(
            kind="refund",
            original=sale["key"],
            lines=[line],
            payments=[{"method": "card", "amount": "100.00"}],
        )
        send(store, refund)
        data = store.post(f"{REGISTER_URL}close/").data
        assert data["closed_at"]
        assert data["totals"] == {
            "receipts": "2",
            "sales": "200.00",
            "refunds": "100.00",
            "cash": "50.00",
            "card": "50.00",
            "online": "0.00",
            "cash_start": "0.00",
            "cash_in": "0.00",
            "cash_out": "0.00",
            "cash_left": "50.00",
        }
        assert store.get(REGISTER_URL).data["shift"] is None

    def test_close_closed(self, store, register) -> None:
        """Уже закрита."""
        response = store.post(f"{REGISTER_URL}close/")
        assert response.status_code == 400

    def test_close_with_waiting(
        self, store, make_data, break_provider
    ) -> None:
        """Є чеки в черзі."""
        open_shift(store)
        break_provider(ProviderUnavailable("Немає відповіді"))
        send(store, make_data())
        assert store.post(f"{REGISTER_URL}close/").status_code == 400
        assert Shift.objects.filter(closed_at=None).exists()

    def test_open_unavailable(self, store, register, break_provider) -> None:
        """ПРРО не відповідає."""
        break_provider(ProviderUnavailable("Немає відповіді"), "open_shift")
        response = store.post(f"{REGISTER_URL}open/", {"cashier": "olena"})
        assert response.status_code == 503
        assert not Shift.objects.exists()

    def test_site(self, store, site, make_data) -> None:
        """Зміна сайту."""
        payments = [{"method": "online", "amount": "200.00"}]
        data = make_data(register="site", cashier="", payments=payments)
        assert send(store, data)["status"] == "done"
        assert close_auto_shifts() == 1
        assert close_auto_shifts() == 0

    def test_site_unavailable(
        self, store, site, make_data, break_provider
    ) -> None:
        """Зміна сайту не відкрилась."""
        break_provider(ProviderUnavailable("Немає відповіді"), "open_shift")
        assert send(store, make_data(register="site"))["status"] == "waiting"
        assert not Shift.objects.exists()

    def test_site_not_closed(
        self, store, site, make_data, break_provider
    ) -> None:
        """Зміна сайту не закрилась."""
        send(store, make_data(register="site"))
        break_provider(ProviderUnavailable("Немає відповіді"), "close_shift")
        assert close_auto_shifts() == 0


class TestCash:
    """Готівка в касі."""

    @pytest.fixture
    def move(self, store, register) -> Callable:
        """Внести або вилучити."""

        def make(kind: str, amount: str, key: str | None = None):
            """Запит."""
            data = {
                "key": key or str(uuid4()),
                "kind": kind,
                "amount": amount,
                "cashier": "olena",
                "comment": "розмін",
            }
            return store.post(f"{REGISTER_URL}cash/", data, format="json")

        return make

    def test_move(self, store, manager, make_data, move) -> None:
        """Внесли, продали, вилучили."""
        shift = open_shift(store)
        assert move("in", "500.00").data["totals"]["cash_in"] == "500.00"
        send(store, make_data())
        totals = move("out", "650.00").data["totals"]
        assert totals["cash"] == "200.00"
        assert totals["cash_out"] == "650.00"
        assert totals["cash_left"] == "50.00"
        page = manager.get(f"/shifts/{shift['id']}/").content.decode()
        assert "службова видача" in page
        store.post(f"{REGISTER_URL}close/")
        assert open_shift(store)["totals"]["cash_start"] == "50.00"

    def test_too_much(self, store, move) -> None:
        """Більше, ніж є."""
        open_shift(store)
        move("in", "100.00")
        response = move("out", "100.01")
        assert response.status_code == 400
        assert "100.00" in response.data["detail"]
        assert CashOperation.objects.count() == 1

    def test_same_key(self, store, move) -> None:
        """Подвійне натискання."""
        open_shift(store)
        key = str(uuid4())
        move("in", "100.00", key)
        assert move("in", "100.00", key).data["totals"]["cash_in"] == "100.00"
        operation = CashOperation.objects.get()
        assert str(operation) == "службове внесення: 100.00"

    def test_without_shift(self, move) -> None:
        """Зміну закрито."""
        assert move("in", "100.00").status_code == 400

    def test_unavailable(self, store, move, break_provider) -> None:
        """ПРРО не відповідає."""
        open_shift(store)
        break_provider(ProviderUnavailable("Немає відповіді"), "move_cash")
        assert move("in", "100.00").status_code == 503
        assert not CashOperation.objects.exists()


class TestJournal:
    """Журнал."""

    def test_pages(self, store, manager, make_data) -> None:
        """Чеки і зміни."""
        open_shift(store)
        send(store, make_data())
        receipt = Receipt.objects.get()
        page = manager.get("/").content.decode()
        assert receipt.fiscal_number in page
        page = manager.get("/?status=waiting").content.decode()
        assert receipt.fiscal_number not in page
        page = manager.get(f"/receipts/{receipt.pk}/").content.decode()
        assert "Ліхтар" in page
        assert "Київ" in manager.get("/shifts/").content.decode()
        page = manager.get(f"/shifts/{receipt.shift_id}/").content.decode()
        assert "200,00" in page or "200.00" in page

    def test_retry(
        self, store, manager, make_data, break_provider, monkeypatch
    ) -> None:
        """Надіслати ще раз."""
        open_shift(store)
        break_provider(ProviderRejected("Невірна ставка"))
        send(store, make_data())
        receipt = Receipt.objects.get()
        url = f"/receipts/{receipt.pk}/"
        assert "Надіслати ще раз" in manager.get(url).content.decode()
        monkeypatch.undo()
        manager.post(f"{url}retry/")
        receipt.refresh_from_db()
        assert receipt.status == "done"

    def test_english(self, manager) -> None:
        """Англійська."""
        page = manager.get("/", headers={"accept-language": "en"})
        assert "Receipts" in page.content.decode()

    @pytest.mark.parametrize("url", ["/", "/shifts/"])
    def test_access(self, client, db, url: str) -> None:
        """Гість."""
        response = client.get(url)
        assert response.status_code == 302
        assert client.get(response.url).status_code == 200

    def test_admin(self, admin_client, store, make_data) -> None:
        """Адмінка лише читає."""
        send(store, make_data())
        receipt = Receipt.objects.get()
        url = reverse("admin:receipts_receipt_change", args=[receipt.pk])
        assert "Ліхтар" in admin_client.get(url).content.decode()


def test_api_access(client, manager, register) -> None:
    """Лише магазин."""
    assert APIClient().get(REGISTER_URL).status_code == 401
    assert manager.get(REGISTER_URL).status_code == 403


def test_seed(db, settings, client) -> None:
    """Каси і користувачі."""
    settings.STORE_PASSWORD = "test-password"
    settings.MANAGER_PASSWORD = ""
    call_command("seed_fiscal")
    call_command("seed_fiscal")
    assert CashRegister.objects.count() == 4
    data = {"username": "store", "password": "test-password"}
    token = client.post("/api/token/", data).json()["access"]
    headers = {"authorization": f"Bearer {token}"}
    assert client.get(REGISTER_URL, headers=headers).status_code == 200


def test_str(store, make_data) -> None:
    """Назви."""
    shift = open_shift(store)
    send(store, make_data())
    assert str(Shift.objects.get()) == f"№{shift['id']}, Київ"
    assert str(Receipt.objects.get()) == "продаж №1"
    assert str(ReceiptLine.objects.get()) == "Ліхтар x 2.000"
    assert str(ReceiptPayment.objects.get()) == "готівка: 200.00"
    assert str(FiscalAttempt.objects.get()).endswith("OK")
