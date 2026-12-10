from collections.abc import Callable
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from rest_framework.test import APIClient

from receipts.models import CashRegister


@pytest.fixture(autouse=True)
def clear_cache() -> None:
    """Чистий кеш."""
    cache.clear()


def make_user(username: str, *codenames: str):
    """Користувач з правами."""
    user = get_user_model().objects.create_user(username)
    user.user_permissions.set(
        Permission.objects.filter(codename__in=codenames)
    )
    return user


@pytest.fixture
def store(db) -> APIClient:
    """Магазин."""
    client = APIClient()
    client.force_authenticate(make_user("store", "add_receipt"))
    return client


@pytest.fixture
def manager(client, db):
    """Менеджер."""
    client.force_login(make_user("manager", "view_receipt", "change_receipt"))
    return client


@pytest.fixture
def register(db) -> CashRegister:
    """Каса магазину."""
    return CashRegister.objects.create(code="001", name="Київ")


@pytest.fixture
def site(db) -> CashRegister:
    """Каса сайту."""
    return CashRegister.objects.create(
        code="site", name="Сайт", auto_shift=True
    )


@pytest.fixture
def make_data(register: CashRegister) -> Callable:
    """Дані чека."""

    def make(**changes) -> dict:
        """Новий чек."""
        data = {
            "key": str(uuid4()),
            "register": register.code,
            "kind": "sale",
            "original": None,
            "number": 1,
            "cashier": "olena",
            "lines": [
                {
                    "code": "10",
                    "name": "Ліхтар",
                    "price": "100.00",
                    "quantity": "2.000",
                }
            ],
            "payments": [{"method": "cash", "amount": "200.00"}],
        }
        return {**data, **changes}

    return make
