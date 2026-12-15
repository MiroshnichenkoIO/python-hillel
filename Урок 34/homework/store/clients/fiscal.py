import logging

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils.translation import gettext as _

logger = logging.getLogger("clients")

TIMEOUT = 25
SHIFT_TIMEOUT = 90
TOKEN_KEY = "fiscal-token"
TOKEN_TTL = 20 * 60


class FiscalUnavailable(Exception):
    """Сервіс чеків не відповідає."""


class FiscalError(Exception):
    """Сервіс чеків відмовив."""


def send(
    method: str,
    path: str,
    data: dict | None,
    token: str = "",
    timeout: int = TIMEOUT,
) -> dict:
    """Один запит."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = requests.request(
            method,
            f"{settings.FISCAL_URL}/api/{path}",
            json=data,
            headers=headers,
            timeout=timeout,
        )
        result = response.json()
    except requests.RequestException as error:
        logger.warning("Сервіс чеків не відповідає: %s", error)
        raise FiscalUnavailable(_("Сервіс чеків не відповідає")) from error

    if response.status_code == 401:
        cache.delete(TOKEN_KEY)
    if response.status_code >= 500 or response.status_code == 401:
        logger.warning("Сервіс чеків: %s", response.status_code)
        raise FiscalUnavailable(_("Сервіс чеків не відповідає"))
    if response.status_code >= 400:
        raise FiscalError(result.get("detail") or str(result))
    return result


def get_token() -> str:
    """Токен із кешу або новий."""
    token = cache.get(TOKEN_KEY)
    if token is None:
        data = {
            "username": settings.FISCAL_USER,
            "password": settings.FISCAL_PASSWORD,
        }
        token = send("POST", "token/", data)["access"]
        cache.set(TOKEN_KEY, token, TOKEN_TTL)
    return token


def call(
    method: str,
    path: str,
    data: dict | None = None,
    timeout: int = TIMEOUT,
) -> dict:
    """Запит із токеном."""
    if not settings.FISCAL_URL:
        raise FiscalUnavailable(_("Сервіс чеків не налаштовано"))
    return send(method, path, data, get_token(), timeout)


def get_register(code: str) -> dict:
    """Каса і зміна."""
    return call("GET", f"registers/{code}/")


def open_shift(code: str, cashier: str) -> dict:
    """Відкрити зміну."""
    data = {"cashier": cashier}
    return call("POST", f"registers/{code}/open/", data, SHIFT_TIMEOUT)


def close_shift(code: str) -> dict:
    """Закрити зміну."""
    return call("POST", f"registers/{code}/close/", None, SHIFT_TIMEOUT)


def move_cash(code: str, data: dict) -> dict:
    """Внести або вилучити готівку."""
    return call("POST", f"registers/{code}/cash/", data)


def send_receipt(data: dict) -> dict:
    """Надіслати чек."""
    return call("POST", "receipts/", data)
