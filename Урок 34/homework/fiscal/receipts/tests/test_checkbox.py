from unittest.mock import Mock
from uuid import uuid4

import pytest
import requests
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from receipts.models import CashRegister, Receipt, Shift
from receipts.providers import checkbox
from receipts.services import register_receipt

from .test_receipts import REGISTER_URL, URL, open_shift, send


class FakeCheckbox:
    """Checkbox у пам'яті."""

    def __init__(self) -> None:
        """Стан."""
        self.calls = []
        self.shift = None
        self.receipts = {}
        self.receipt_status = "DONE"
        self.shift_status = "OPENED"
        self.lose_answer = False

    def answer(self, path: str, data: dict | None) -> tuple[int, object]:
        """Відповідь за адресою."""
        if path == "cashier/signinPinCode":
            return 200, {"access_token": "abc"}
        if path == "cashier/shift":
            return 200, self.shift
        if path == "shifts":
            self.shift = {"status": self.shift_status}
            return 201, self.shift
        if path == "shifts/close":
            self.shift = None
            return 202, {"status": "CLOSING"}
        if path in ("receipts/sell", "receipts/service"):
            self.receipts[data["id"]] = data
            if self.lose_answer:
                raise requests.ReadTimeout("відповідь загубилась")
            return 201, {"status": "CREATED"}
        key = path.removeprefix("receipts/")
        if key not in self.receipts:
            return 404, {"message": "Чек не знайдено"}
        return 200, {"status": self.receipt_status, "fiscal_code": "ABC-1"}

    def request(self, method: str, url: str, **kwargs) -> Mock:
        """Запит."""
        path = url.removeprefix("https://api.checkbox.ua/api/v1/")
        self.calls.append(path)
        status, data = self.answer(path, kwargs["json"])
        return Mock(status_code=status, json=lambda: data)


@pytest.fixture
def service(settings, monkeypatch, register: CashRegister) -> FakeCheckbox:
    """Каса з Checkbox."""
    settings.CHECKBOX_LICENSE_KEY = "test-key"
    settings.CHECKBOX_PIN_CODE = "0000"
    register.provider = CashRegister.Provider.CHECKBOX
    register.save()
    fake = FakeCheckbox()
    monkeypatch.setattr(requests, "request", fake.request)
    monkeypatch.setattr(checkbox.time, "sleep", lambda seconds: None)
    return fake


def test_day(store, make_data, service) -> None:
    """Весь день каси."""
    open_shift(store)
    sale = make_data()
    result = send(store, sale)
    assert result["status"] == "done"
    assert result["fiscal_number"] == "ABC-1"
    assert result["url"] == f"https://check.checkbox.ua/{sale['key']}"

    refund = make_data(kind="refund", original=sale["key"])
    send(store, refund)
    data = service.receipts[refund["key"]]
    assert data["related_receipt_id"] == sale["key"]
    assert data["goods"][0]["is_return"] is True

    assert store.post(f"{REGISTER_URL}close/").status_code == 200
    assert service.shift is None
    assert service.calls.count("cashier/signinPinCode") == 1


def test_cash(store, service) -> None:
    """Службовий чек: видача з мінусом."""
    open_shift(store)
    for kind in ("in", "out"):
        data = {
            "key": str(uuid4()),
            "kind": kind,
            "amount": "200.50",
            "cashier": "olena",
        }
        response = store.post(f"{REGISTER_URL}cash/", data, format="json")
        assert response.status_code == 200
    sent = [data["payment"]["value"] for data in service.receipts.values()]
    assert sent == [20050, -20050]


def test_data(store, make_data, service) -> None:
    """Копійки і тисячні."""
    open_shift(store)
    line = {"code": "7", "name": "Сухпай", "price": "19.99"}
    sale = make_data(
        lines=[{**line, "quantity": "1.500"}],
        payments=[
            {"method": "cash", "amount": "10.00"},
            {"method": "card", "amount": "19.99"},
        ],
    )
    send(store, sale)
    data = service.receipts[sale["key"]]
    assert data["goods"] == [
        {
            "good": {"code": "7", "name": "Сухпай", "price": 1999},
            "quantity": 1500,
            "is_return": False,
        }
    ]
    assert data["payments"] == [
        {"type": "CASH", "label": "Готівка", "value": 1000},
        {"type": "CASHLESS", "label": "Картка", "value": 1999},
    ]
    assert data["cashier_name"] == "olena"


def test_lost_answer(store, make_data, service) -> None:
    """Другий чек не створюємо."""
    open_shift(store)
    service.lose_answer = True
    assert send(store, make_data())["status"] == "waiting"
    assert register_receipt(Receipt.objects.get().pk) == "done"
    assert service.calls.count("receipts/sell") == 1


@pytest.mark.parametrize(
    "answer, status",
    [("CREATED", "waiting"), ("ERROR", "error"), ("CANCELLED", "error")],
)
def test_receipt_status(
    store, make_data, service, answer: str, status: str
) -> None:
    """Стан у Checkbox."""
    open_shift(store)
    service.receipt_status = answer
    assert send(store, make_data())["status"] == status


@pytest.mark.parametrize(
    "code, status", [(400, "error"), (403, "error"), (500, "waiting")]
)
def test_bad_answer(
    store, make_data, service, monkeypatch, code: int, status: str
) -> None:
    """Відмова або збій."""
    open_shift(store)
    answer = Mock(status_code=code, json=lambda: {"message": "Ліміт чеків"})
    monkeypatch.setattr(requests, "request", lambda *args, **kwargs: answer)
    result = send(store, make_data())
    assert result["status"] == status
    if status == "error":
        assert result["message"] == "Ліміт чеків"


def test_not_json(store, make_data, service, monkeypatch) -> None:
    """Не JSON."""
    open_shift(store)
    error = requests.JSONDecodeError("погано", "", 0)
    answer = Mock(status_code=200, json=Mock(side_effect=error))
    monkeypatch.setattr(requests, "request", lambda *args, **kwargs: answer)
    assert send(store, make_data())["status"] == "waiting"


def test_shift_not_ready(store, service) -> None:
    """Зміна ще відкривається."""
    service.shift_status = "CREATED"
    response = store.post(f"{REGISTER_URL}open/", {"cashier": "olena"})
    assert response.status_code == 503
    assert not Shift.objects.exists()
    service.shift = {"status": "OPENED"}
    open_shift(store)
    assert service.calls.count("shifts") == 1


def test_without_keys(store, make_data, service, settings) -> None:
    """Без ключів."""
    settings.CHECKBOX_LICENSE_KEY = ""
    response = store.post(f"{REGISTER_URL}open/", {"cashier": "olena"})
    assert response.status_code == 503
    assert store.post(URL, make_data(), format="json").status_code == 200
    assert service.calls == []


def test_one_register(service, site) -> None:
    """Checkbox лише на одній касі."""
    site.provider = CashRegister.Provider.CHECKBOX
    with pytest.raises(ValidationError, match="іншої каси"):
        site.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        site.save()
