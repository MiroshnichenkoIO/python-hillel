from datetime import datetime, timezone
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APITestCase

from .models import Book, Category, Review


class DiscountTests(APITestCase):
    """Знижка."""

    def setUp(self) -> None:
        """Дані."""
        cache.clear()
        date = datetime(1840, 1, 1, tzinfo=timezone.utc)
        self.kobzar = Book.objects.create(title="Kobzar", author="Shevchenko", price=Decimal("250.00"), published_date=date)
        self.zakhar = Book.objects.create(title="Zakhar", author="Franko", price=Decimal("300.00"), published_date=date)
        self.url = f"/api/books/{self.kobzar.pk}/discount/"
        self.user = User.objects.create_user(username="owner")
        Book.objects.update(owner=self.user)
        self.client.force_authenticate(self.user)

    def test_discount_saved_price_kept(self) -> None:
        """Ціна лишається."""
        response = self.client.post(self.url, {"discount_percent": 10}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["price"], "250.00")
        self.assertEqual(response.data["discount"], "10.00")
        self.assertEqual(response.data["final_price"], "225.00")
        self.kobzar.refresh_from_db()
        self.assertEqual(self.kobzar.price, Decimal("250.00"))
        self.assertEqual(self.kobzar.discount, Decimal("10.00"))

    def test_fraction_and_string(self) -> None:
        """Дріб і рядок."""
        response = self.client.post(self.url, {"discount_percent": "12.5"}, format="json")
        self.assertEqual(response.data["final_price"], "218.75")

    def test_zero_removes_discount(self) -> None:
        """Нуль знімає."""
        self.client.post(self.url, {"discount_percent": 10}, format="json")
        response = self.client.post(self.url, {"discount_percent": 0}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["final_price"], "250.00")

    def test_bad_values(self) -> None:
        """Погані значення."""
        for body in [{}, {"discount_percent": "abc"}, {"discount_percent": 150}, {"discount_percent": -5}, {"discount_percent": "NaN"}]:
            cache.clear()
            response = self.client.post(self.url, body, format="json")
            self.assertEqual(response.status_code, 400, body)
        self.kobzar.refresh_from_db()
        self.assertEqual(self.kobzar.discount, Decimal("0"))

    def test_discount_not_editable_by_put(self) -> None:
        """Лише через discount."""
        response = self.client.patch(f"/api/books/{self.kobzar.pk}/", {"discount": 50}, format="json")
        self.assertEqual(response.status_code, 200)
        self.kobzar.refresh_from_db()
        self.assertEqual(self.kobzar.discount, Decimal("0"))

    def test_filters(self) -> None:
        """Фільтри."""
        self.client.post(self.url, {"discount_percent": 20}, format="json")
        cases = {
            "has_discount=true": ["Kobzar"],
            "has_discount=false": ["Zakhar"],
            "min_discount=15": ["Kobzar"],
            "max_final_price=250": ["Kobzar"],
            "min_final_price=250": ["Zakhar"],
            "max_price=250&has_discount=true": ["Kobzar"],
        }
        for query, titles in cases.items():
            cache.clear()
            response = self.client.get(f"/api/books/?{query}")
            self.assertEqual([b["title"] for b in response.data["results"]], titles, query)


class CategoryTests(APITestCase):
    """Категорії."""

    def setUp(self) -> None:
        """Дані."""
        cache.clear()
        self.poetry = Category.objects.create(name="Poetry")
        self.prose = Category.objects.create(name="Prose", description="Novels")
        self.kobzar = Book.objects.create(
            title="Kobzar", author="Shevchenko", price=Decimal("250.00"),
            published_date=datetime(1840, 1, 1, tzinfo=timezone.utc), category=self.poetry,
        )
        self.zakhar = Book.objects.create(
            title="Zakhar", author="Franko", price=Decimal("300.00"),
            published_date=datetime(1883, 1, 1, tzinfo=timezone.utc), category=self.prose,
        )
        self.boryslav = Book.objects.create(
            title="Boryslav", author="Franko", price=Decimal("100.00"),
            published_date=datetime(1882, 1, 1, tzinfo=timezone.utc), category=self.prose,
        )
        self.nothing = Book.objects.create(
            title="Nothing", author="Nobody", price=Decimal("50.00"),
            published_date=datetime(2000, 1, 1, tzinfo=timezone.utc),
        )
        self.user = User.objects.create_user(username="owner")
        Book.objects.update(owner=self.user)
        self.client.force_authenticate(self.user)

    def titles(self, query: str) -> list[str]:
        """Назви."""
        cache.clear()
        response = self.client.get(f"/api/books/?{query}")
        return [b["title"] for b in response.data["results"]]

    def test_detail_nested_category(self) -> None:
        """Вкладений об'єкт."""
        response = self.client.get(f"/api/books/{self.zakhar.pk}/")
        self.assertEqual(response.data["category"], {"id": self.prose.pk, "name": "Prose", "description": "Novels"})
        self.assertNotIn("category_name", response.data)

    def test_create_with_category_name(self) -> None:
        """Створення."""
        body = {"title": "New", "author": "A", "price": "10.00", "published_date": "2020-01-01T00:00:00Z", "category_name": "Poetry"}
        response = self.client.post("/api/books/", body, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["category"]["name"], "Poetry")

    def test_unknown_category_name(self) -> None:
        """Немає категорії."""
        body = {"title": "New", "author": "A", "price": "10.00", "published_date": "2020-01-01T00:00:00Z", "category_name": "Horror"}
        response = self.client.post("/api/books/", body, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("category_name", response.data)

    def test_patch_category_and_remove(self) -> None:
        """Зміна категорії."""
        url = f"/api/books/{self.kobzar.pk}/"
        response = self.client.patch(url, {"category_name": "Prose"}, format="json")
        self.assertEqual(response.data["category"]["name"], "Prose")
        response = self.client.patch(url, {"category_name": None}, format="json")
        self.assertIsNone(response.data["category"])
        response = self.client.patch(url, {"title": "Kobzar 2"}, format="json")
        self.assertIsNone(response.data["category"])

    def test_filters(self) -> None:
        """Фільтри."""
        self.assertEqual(self.titles("category__name=Prose"), ["Zakhar", "Boryslav"])
        self.assertEqual(self.titles("category__name__icontains=poe"), ["Kobzar"])
        self.assertEqual(self.titles(f"category={self.poetry.pk}"), ["Kobzar"])
        self.assertEqual(self.titles("published_date__gte=1882-06-01"), ["Zakhar", "Nothing"])
        self.assertEqual(self.titles("published_date__gte=1880-01-01&published_date__lte=1890-01-01"), ["Zakhar", "Boryslav"])
        self.assertEqual(self.titles("category__name=Prose&max_price=200"), ["Boryslav"])

    def test_update_price(self) -> None:
        """Нова ціна."""
        url = f"/api/books/{self.kobzar.pk}/update_price/"
        response = self.client.patch(url, {"price": "199.90"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["new_price"], Decimal("199.90"))
        self.kobzar.refresh_from_db()
        self.assertEqual(self.kobzar.price, Decimal("199.90"))

    def test_update_price_zero_allowed(self) -> None:
        """Нуль можна."""
        response = self.client.patch(f"/api/books/{self.kobzar.pk}/update_price/", {"price": 0}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_update_price_bad(self) -> None:
        """Погана ціна."""
        url = f"/api/books/{self.kobzar.pk}/update_price/"
        for body in [{}, {"price": "abc"}, {"price": -1}, {"price": "NaN"}, {"price": 10 ** 9}]:
            cache.clear()
            self.assertEqual(self.client.patch(url, body, format="json").status_code, 400, body)
        cache.clear()
        self.assertEqual(self.client.post(url, {"price": 1}, format="json").status_code, 405)
        self.kobzar.refresh_from_db()
        self.assertEqual(self.kobzar.price, Decimal("250.00"))

    def test_statistics_by_category(self) -> None:
        """Статистика."""
        response = self.client.get("/api/books/statistics_by_category/")
        self.assertEqual(response.status_code, 200)
        data = {row["name"]: row for row in response.data["data"]}
        self.assertEqual(data["Poetry"]["total_books"], 1)
        self.assertEqual(data["Prose"]["total_books"], 2)
        self.assertEqual(data["Prose"]["average_price"], Decimal("200"))

    def test_empty_category_in_statistics(self) -> None:
        """Порожня категорія."""
        Category.objects.create(name="Empty")
        response = self.client.get("/api/books/statistics_by_category/")
        row = [r for r in response.data["data"] if r["name"] == "Empty"][0]
        self.assertEqual(row["total_books"], 0)
        self.assertIsNone(row["average_price"])


    def test_detail_reviews(self) -> None:
        """Відгуки."""
        Review.objects.create(book=self.kobzar, author_name="Ivan", text="Super", rating=5)
        Review.objects.create(book=self.kobzar, author_name="Olha", rating=4)
        response = self.client.get(f"/api/books/{self.kobzar.pk}/")
        self.assertEqual([r["author_name"] for r in response.data["reviews"]], ["Ivan", "Olha"])
        self.assertEqual(response.data["reviews"][0]["rating"], 5)
        self.assertEqual(self.kobzar.reviews.count(), 2)
        response = self.client.get(f"/api/books/{self.zakhar.pk}/")
        self.assertEqual(response.data["reviews"], [])


class JwtTests(APITestCase):
    """JWT."""

    def setUp(self):
        cache.clear()
        reader = User.objects.create_user(username="reader", password="pass-12345")
        User.objects.create_user(username="stranger", password="pass-67890")
        self.book = Book.objects.create(
            owner=reader,
            title="Кобзар", author="Шевченко", price=Decimal("200.00"),
            published_date=datetime(1840, 1, 1, tzinfo=timezone.utc),
        )

    def get_tokens(self):
        """Пара токенів."""
        response = self.client.post(
            "/api/token/",
            {"username": "reader", "password": "pass-12345"},
        )
        self.assertEqual(response.status_code, 200)
        return response.data

    def test_obtain_pair(self):
        tokens = self.get_tokens()
        self.assertEqual(set(tokens), {"access", "refresh"})
        self.assertEqual(tokens["access"].count("."), 2)

    def test_wrong_password(self):
        response = self.client.post(
            "/api/token/", {"username": "reader", "password": "bad"},
        )
        self.assertEqual(response.status_code, 401)

    def test_read_without_token(self):
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 200)

    def test_write_without_token(self):
        response = self.client.patch(
            f"/api/books/{self.book.pk}/", {"price": "1.00"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response["WWW-Authenticate"], 'Bearer realm="api"')

    def test_write_with_token(self):
        access = self.get_tokens()["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.patch(
            f"/api/books/{self.book.pk}/", {"price": "1.00"},
        )
        self.assertEqual(response.status_code, 200)

    def test_broken_token(self):
        access = self.get_tokens()["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}x")
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 401)

    def test_refresh(self):
        refresh = self.get_tokens()["refresh"]
        response = self.client.post(
            "/api/token/refresh/", {"refresh": refresh},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)

    def test_write_not_owner(self):
        response = self.client.post(
            "/api/token/",
            {"username": "stranger", "password": "pass-67890"},
        )
        access = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.patch(
            f"/api/books/{self.book.pk}/", {"price": "1.00"},
        )
        self.assertEqual(response.status_code, 403)

    def test_create_sets_owner(self):
        access = self.get_tokens()["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.post(
            "/api/books/",
            {"title": "Мойсей", "author": "Франко", "price": "120.00",
             "published_date": "1905-01-01T00:00:00Z", "owner": "stranger"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner"], "reader")
