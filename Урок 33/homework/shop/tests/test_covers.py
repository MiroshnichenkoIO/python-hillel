from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse

from shop.covers import BOOK_COVERS
from shop.models import Book
from shop.tests.factories import BookFactory

COVER = "https://covers.openlibrary.org/b/id/1-L.jpg"


@pytest.mark.django_db
class TestCovers:
    """Обкладинки."""

    def test_cover_in_catalog(self, client) -> None:
        """Каталог."""
        BookFactory(cover_url=COVER)
        response = client.get(reverse("shop:book_list"))
        assert f'src="{COVER}"' in response.content.decode()

    def test_cover_on_detail(self, client) -> None:
        """Сторінка книги."""
        book = BookFactory(cover_url=COVER)
        response = client.get(reverse("shop:book_detail", args=[book.pk]))
        assert f'src="{COVER}"' in response.content.decode()

    def test_placeholder_without_cover(self, client, book: Book) -> None:
        """Заглушка."""
        response = client.get(reverse("shop:book_detail", args=[book.pk]))
        content = response.content.decode()
        assert "<img" not in content
        assert "bi-book" in content

    def test_seed_sets_covers(self) -> None:
        """Сид."""
        call_command("seed_shop", stdout=StringIO())
        book = Book.objects.get(title="Смерть на Нілі")
        assert book.cover_url == BOOK_COVERS["Смерть на Нілі"]
