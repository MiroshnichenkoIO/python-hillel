from decimal import Decimal

import pytest
from django.urls import reverse

from shop.models import Product
from shop.services import set_price, set_stock
from shop.tests.factories import ProductFactory


@pytest.fixture
def product(db) -> Product:
    """Ліхтар."""
    return ProductFactory(name="Ліхтар", price="100.00", stock=5)


def add(client, product: Product, quantity: int = 1) -> None:
    """Додати в кошик."""
    url = reverse("cart:cart_add", args=[product.pk])
    client.post(url, {"quantity": quantity})


class TestCart:
    """Кошик."""

    def test_new_price(self, client, product) -> None:
        """Нова ціна."""
        add(client, product, 2)
        set_price(product, Decimal("150.00"))
        response = client.get(reverse("cart:cart_detail"))
        assert response.context["cart"].get_total_price() == Decimal("300")

    def test_no_stock(self, client, product) -> None:
        """Немає на складі."""
        set_stock(product, Decimal("0"))
        add(client, product)
        response = client.get(reverse("cart:cart_detail"))
        assert len(response.context["cart"]) == 0
