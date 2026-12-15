import logging
import time
from decimal import Decimal
from uuid import UUID

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils.translation import gettext as _

from receipts.models import (
    CashOperation,
    Receipt,
    ReceiptPayment,
    Shift,
)

from .base import (
    FiscalProvider,
    FiscalResult,
    ProviderRejected,
    ProviderUnavailable,
)

logger = logging.getLogger("receipts")

RECEIPT_URL = "https://check.checkbox.ua/"
TIMEOUT = 10
TOKEN_KEY = "checkbox-token"
TOKEN_TTL = 12 * 60 * 60
CHECKS = 5
PAUSE = 1


def to_kopecks(amount: Decimal) -> int:
    """Гривні в копійки."""
    return int(amount * 100)


def get_receipt_data(receipt: Receipt) -> dict:
    """Чек для Checkbox."""
    is_refund = receipt.kind == Receipt.Kind.REFUND
    data = {
        "id": str(receipt.key),
        "goods": [
            {
                "good": {
                    "code": line.code,
                    "name": line.name,
                    "price": to_kopecks(line.price),
                },
                "quantity": int(line.quantity * 1000),
                "is_return": is_refund,
            }
            for line in receipt.lines.all()
        ],
        "payments": [
            {
                "type": (
                    "CASH"
                    if payment.method == ReceiptPayment.Method.CASH
                    else "CASHLESS"
                ),
                "label": payment.get_method_display().capitalize(),
                "value": to_kopecks(payment.amount),
            }
            for payment in receipt.payments.all()
        ],
    }
    if receipt.cashier:
        data["cashier_name"] = receipt.cashier
    if receipt.original:
        data["related_receipt_id"] = str(receipt.original.key)
    return data


class CheckboxProvider(FiscalProvider):
    """Сервіс Checkbox."""

    def send(
        self, method: str, path: str, data: dict | None, token: str = ""
    ) -> requests.Response:
        """Один запит."""
        headers = {
            "X-Client-Name": "pos-store",
            "X-Client-Version": "1.0",
            "X-License-Key": settings.CHECKBOX_LICENSE_KEY,
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            response = requests.request(
                method,
                f"{settings.CHECKBOX_URL}/api/v1/{path}",
                json=data,
                headers=headers,
                timeout=TIMEOUT,
            )
        except requests.RequestException as error:
            logger.warning("Checkbox не відповідає: %s", error)
            raise ProviderUnavailable(_("Checkbox не відповідає")) from error

        if response.status_code in (401, 429) or response.status_code >= 500:
            logger.warning("Checkbox: %s", response.status_code)
            raise ProviderUnavailable(_("Checkbox не відповідає"))
        return response

    def read(self, response: requests.Response) -> dict | None:
        """Відповідь або відмова."""
        try:
            result = response.json()
        except requests.JSONDecodeError as error:
            raise ProviderUnavailable(_("Checkbox не відповідає")) from error
        if response.status_code >= 400:
            raise ProviderRejected(str(result.get("message") or result)[:300])
        return result

    def get_token(self) -> str:
        """Токен касира."""
        token = cache.get(TOKEN_KEY)
        if token is None:
            data = {"pin_code": settings.CHECKBOX_PIN_CODE}
            response = self.send("POST", "cashier/signinPinCode", data)
            token = self.read(response)["access_token"]
            cache.set(TOKEN_KEY, token, TOKEN_TTL)
        return token

    def call(
        self, method: str, path: str, data: dict | None = None
    ) -> requests.Response:
        """Запит із токеном."""
        if not settings.CHECKBOX_LICENSE_KEY:
            raise ProviderUnavailable(_("Ключі Checkbox не налаштовано"))
        try:
            return self.send(method, path, data, self.get_token())
        except ProviderUnavailable:
            cache.delete(TOKEN_KEY)
            raise

    def get_shift_status(self) -> str:
        """Стан зміни в Checkbox."""
        shift = self.read(self.call("GET", "cashier/shift"))
        return shift["status"] if shift else "CLOSED"

    def wait_shift(self, status: str) -> None:
        """Дочекатися зміни."""
        for _number in range(CHECKS):
            if self.get_shift_status() == status:
                return
            time.sleep(PAUSE)
        raise ProviderUnavailable(_("Checkbox ще обробляє зміну"))

    def open_shift(self, shift: Shift) -> None:
        """Відкрити зміну."""
        if self.get_shift_status() == "CLOSED":
            self.read(self.call("POST", "shifts", {}))
        self.wait_shift("OPENED")

    def close_shift(self, shift: Shift) -> None:
        """Закрити зміну."""
        if self.get_shift_status() == "OPENED":
            self.read(self.call("POST", "shifts/close", {}))
        self.wait_shift("CLOSED")

    def move_cash(self, operation: CashOperation) -> None:
        """Службовий чек: видача зі знаком мінус."""
        value = to_kopecks(operation.amount)
        if operation.kind == CashOperation.Kind.OUT:
            value = -value
        data = {
            "id": str(operation.key),
            "payment": {"type": "CASH", "value": value},
        }
        self.register(operation.key, "receipts/service", data)

    def send_receipt(self, receipt: Receipt) -> FiscalResult:
        """Зареєструвати чек."""
        data = get_receipt_data(receipt)
        result = self.register(receipt.key, "receipts/sell", data)
        return FiscalResult(
            number=result["fiscal_code"] or "",
            url=f"{RECEIPT_URL}{receipt.key}",
        )

    def register(self, key: UUID, create_path: str, data: dict) -> dict:
        """Створити один раз і дочекатися."""
        path = f"receipts/{key}"
        response = self.call("GET", path)
        if response.status_code == 404:
            self.read(self.call("POST", create_path, data))
            time.sleep(PAUSE)
            response = self.call("GET", path)

        result = self.read(response)
        if result["status"] == "DONE":
            return result
        if result["status"] in ("ERROR", "CANCELLED"):
            raise ProviderRejected(_("Checkbox скасував чек"))
        raise ProviderUnavailable(_("Checkbox ще обробляє чек"))
