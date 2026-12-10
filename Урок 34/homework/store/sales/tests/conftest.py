from collections.abc import Callable
from uuid import uuid4

import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIClient

from shop.models import Product, Warehouse
from shop.services import get_online_warehouse
from shop.tests.factories import ProductFactory, UserFactory


def make_client(*codenames: str) -> APIClient:
    """Клієнт з правами."""
    user = UserFactory()
    user.user_permissions.set(
        Permission.objects.filter(codename__in=codenames)
    )
    client = APIClient()
    client.force_authenticate(user)
    client.user = user
    return client


@pytest.fixture
def cashier(db) -> APIClient:
    """Касир."""
    return make_client("add_sale")


@pytest.fixture
def senior(db) -> APIClient:
    """Старший касир."""
    return make_client("add_sale", "refund_sale")


@pytest.fixture
def warehouse(db) -> Warehouse:
    """Магазин."""
    return get_online_warehouse()


@pytest.fixture
def product(warehouse: Warehouse) -> Product:
    """Ліхтар."""
    return ProductFactory(name="Ліхтар", price="100.00", stock=5)


@pytest.fixture
def make_data(product: Product, warehouse: Warehouse) -> Callable:
    """Дані продажу."""

    def make(quantity: int = 1, **changes) -> dict:
        """Новий продаж."""
        data = {
            "key": str(uuid4()),
            "warehouse": warehouse.pk,
            "lines": [{"product": product.pk, "quantity": quantity}],
            "payments": [{"method": "cash", "amount": 100 * quantity}],
        }
        return {**data, **changes}

    return make
