from decimal import Decimal

import pytest
from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from shop.caching import book_key, get_book
from shop.models import Book
from shop.tests.factories import BookFactory


@pytest.mark.django_db
class TestLowLevelCache:
    """Кеш книги."""

    def test_second_call_without_queries(
        self, book: Book, django_assert_num_queries
    ) -> None:
        """Без запитів."""
        # Generated with AI, reviewed and modified
        with django_assert_num_queries(1):
            get_book(book.pk)
        with django_assert_num_queries(0):
            cached = get_book(book.pk)
        assert cached.category.name == book.category.name

    def test_save_clears_book(self, book: Book) -> None:
        """Зміна книги."""
        # Generated with AI, reviewed and modified
        get_book(book.pk)
        book.price = Decimal("999.00")
        book.save()
        assert cache.get(book_key(book.pk)) is None
        assert get_book(book.pk).price == Decimal("999.00")

    def test_delete_clears_book(self, book: Book) -> None:
        """Видалення книги."""
        # Generated with AI, reviewed and modified
        pk = book.pk
        get_book(pk)
        book.delete()
        with pytest.raises(Book.DoesNotExist):
            get_book(pk)

    def test_category_rename_clears_book(self, book: Book) -> None:
        """Зміна категорії."""
        # Generated with AI, reviewed and modified
        get_book(book.pk)
        book.category.name = "Класика"
        book.category.save()
        assert get_book(book.pk).category.name == "Класика"

    def test_detail_page_uses_cache(self, client, book: Book) -> None:
        """Сторінка книги."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:book_detail", args=[book.pk])
        client.get(url)
        with CaptureQueriesContext(connection) as queries:
            response = client.get(url)
        assert "Кобзар" in response.content.decode()
        assert not [q for q in queries if "shop_book" in q["sql"]]

    def test_detail_404(self, client) -> None:
        """Немає книги."""
        # Generated with AI, reviewed and modified
        response = client.get(reverse("shop:book_detail", args=[999]))
        assert response.status_code == 404


@pytest.mark.django_db
class TestFragmentCache:
    """Кеш фрагментів."""

    def test_detail_fragment_saved(self, client, book: Book) -> None:
        """Фрагмент книги."""
        # Generated with AI, reviewed and modified
        client.get(reverse("shop:book_detail", args=[book.pk]))
        key = make_template_fragment_key("book_info", [book.pk, "uk"])
        assert "Кобзар" in cache.get(key)

    def test_list_fragment_cleared(self, client, book: Book) -> None:
        """Зміна картки."""
        # Generated with AI, reviewed and modified
        client.get(reverse("shop:book_list"))
        key = make_template_fragment_key("book_card", [book.pk, "uk"])
        assert cache.get(key) is not None
        book.title = "Гайдамаки"
        book.save()
        assert cache.get(key) is None
        response = client.get(reverse("shop:book_list"))
        assert "Гайдамаки" in response.content.decode()


@pytest.mark.django_db
class TestViewCache:
    """Кеш сторінок."""

    def test_async_list_cached(
        self, client, book: Book, django_assert_num_queries
    ) -> None:
        """Кеш списку."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:book_list_api")
        client.get(url)
        with django_assert_num_queries(0):
            response = client.get(url)
        assert response.json()["count"] == 1

    def test_new_book_clears_list(self, client, book: Book) -> None:
        """Нова книга."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:book_list_api")
        assert client.get(url).json()["count"] == 1
        BookFactory()
        assert client.get(url).json()["count"] == 2

    def test_stats_cleared(self, client, book: Book) -> None:
        """Статистика."""
        # Generated with AI, reviewed and modified
        url = reverse("shop:shop_stats_api")
        assert client.get(url).json()["total_stock"] == 5
        book.stock = 1
        book.save()
        assert client.get(url).json()["total_stock"] == 1

    def test_drf_list_cleared(self, client, book: Book) -> None:
        """Список API."""
        # Generated with AI, reviewed and modified
        url = reverse("book-list")
        assert client.get(url).json()["count"] == 1
        book.delete()
        assert client.get(url).json()["count"] == 0


@pytest.mark.django_db
class TestSentryDebug:
    """Тест Sentry."""

    def test_anonymous_404(self, client) -> None:
        """Гість."""
        # Generated with AI, reviewed and modified
        response = client.get(reverse("shop:sentry_debug"))
        assert response.status_code == 404

    def test_staff_error(self, client, admin_user) -> None:
        """Помилка."""
        # Generated with AI, reviewed and modified
        client.force_login(admin_user)
        with pytest.raises(ZeroDivisionError):
            client.get(reverse("shop:sentry_debug"))
