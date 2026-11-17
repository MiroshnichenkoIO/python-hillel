from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import AnonRateThrottle

from .models import Product


class ProductViewSetTests(APITestCase):
    """ViewSet."""

    def setUp(self) -> None:
        """Дані."""
        cache.clear()
        self.product = Product.objects.create(
            name="Чайник", price=Decimal("850.00"), quantity=5
        )
        self.data = {"name": "Лампа", "price": "320.50", "quantity": 3}
        user = User.objects.create_user(username="seller")
        self.client.force_authenticate(user)

    def test_list(self) -> None:
        """Список."""
        response = self.client.get(reverse("product-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["price"], "850.00")

    def test_create(self) -> None:
        """Створення."""
        response = self.client.post(
            reverse("product-list"), self.data, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["is_available"])
        self.assertEqual(Product.objects.count(), 2)

    def test_create_invalid(self) -> None:
        """Без ціни."""
        response = self.client.post(
            reverse("product-list"), {"name": "Ніж"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", response.data)

    def test_retrieve(self) -> None:
        """Один товар."""
        url = reverse("product-detail", args=[self.product.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Чайник")

    def test_partial_update(self) -> None:
        """PATCH."""
        url = reverse("product-detail", args=[self.product.pk])
        response = self.client.patch(url, {"quantity": 0}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 0)

    def test_read_only(self) -> None:
        """Лише читання."""
        url = reverse("product-detail", args=[self.product.pk])
        self.client.patch(url, {"id": 99}, format="json")
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_delete(self) -> None:
        """Видалення."""
        url = reverse("product-detail", args=[self.product.pk])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get(url).status_code, 404)


class ProductGenericsTests(APITestCase):
    """Generics."""

    def setUp(self) -> None:
        """Дані."""
        cache.clear()
        self.product = Product.objects.create(
            name="Чайник", price=Decimal("850.00")
        )
        user = User.objects.create_user(username="seller")
        self.client.force_authenticate(user)

    def test_list_get_only(self) -> None:
        """Лише GET."""
        url = reverse("product_list")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {}).status_code, 405)

    def test_create_post_only(self) -> None:
        """Лише POST."""
        url = reverse("product_create")
        data = {"name": "Лампа", "price": "320.50"}
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_detail_put(self) -> None:
        """PUT."""
        url = reverse("product_detail", args=[self.product.pk])
        data = {"name": "Чайник 2", "price": "900.00", "quantity": 1}
        response = self.client.put(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Чайник 2")

    def test_detail_not_found(self) -> None:
        """Нема товару."""
        url = reverse("product_detail", args=[999])
        self.assertEqual(self.client.get(url).status_code, 404)


class ProductThrottleTests(APITestCase):
    """Тротлінг."""

    def setUp(self) -> None:
        """Кеш."""
        cache.clear()

    @patch.object(AnonRateThrottle, "THROTTLE_RATES", {"anon": "2/minute"})
    def test_anon_limit(self) -> None:
        """Ліміт."""
        url = reverse("product_list")
        for _ in range(2):
            self.client.get(url)
        response = self.client.get(url)
        self.assertEqual(
            response.status_code, status.HTTP_429_TOO_MANY_REQUESTS
        )
        self.assertIn("Retry-After", response)
