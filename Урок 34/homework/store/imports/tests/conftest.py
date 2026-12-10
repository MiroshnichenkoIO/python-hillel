from uuid import uuid4

import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIClient

from shop.tests.factories import UserFactory


@pytest.fixture
def importer(db):
    """Користувач імпорту."""
    user = UserFactory()
    user.user_permissions.add(
        Permission.objects.get(codename="add_importbatch")
    )
    return user


@pytest.fixture
def api(importer) -> APIClient:
    """Клієнт API."""
    client = APIClient()
    client.force_authenticate(importer)
    return client


@pytest.fixture
def make_data():
    """Пакет з двома товарами."""

    def make(**changes) -> dict:
        """Новий пакет."""
        data = {
            "batch_id": str(uuid4()),
            "source": "test-1c",
            "mode": "delta",
            "price_types": [{"id": "pt1", "name": "Роздрібна"}],
            "warehouses": [
                {
                    "id": "w1",
                    "code": "001",
                    "name": "Київ",
                    "price_type_id": "pt1",
                }
            ],
            "categories": [
                {"id": "c2", "parent_id": "c1", "name": "Ліхтарі"},
                {"id": "c1", "parent_id": None, "name": "Спорядження"},
            ],
            "products": [
                {
                    "id": "p1",
                    "name": "Ліхтар",
                    "category_id": "c2",
                    "barcodes": ["2100000000012"],
                },
                {
                    "id": "p2",
                    "name": "Каремат",
                    "category_id": "c1",
                    "barcodes": ["2100000000029"],
                },
            ],
            "prices": [
                {"product_id": "p1", "price_type_id": "pt1", "price": "250"},
                {"product_id": "p2", "price_type_id": "pt1", "price": "800"},
            ],
            "stocks": [
                {"product_id": "p1", "warehouse_id": "w1", "quantity": "12"},
                {"product_id": "p2", "warehouse_id": "w1", "quantity": "5"},
            ],
        }
        return {**data, **changes}

    return make
