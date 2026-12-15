import pytest

from shop.models import Product
from shop.tests.factories import ProductFactory, UserFactory


@pytest.fixture
def product() -> Product:
    """Товар."""
    return ProductFactory(name="Кобзар", brand="Тарас Шевченко")


@pytest.fixture
def user_client(client):
    """Клієнт з входом."""
    user = UserFactory()
    client.force_login(user)
    client.user = user
    return client
