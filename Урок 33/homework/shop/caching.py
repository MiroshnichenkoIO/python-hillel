from django.conf import settings
from django.core.cache import cache, caches
from django.core.cache.utils import make_template_fragment_key

from .models import Book

FRAGMENTS = ("book_card", "book_info")


def book_key(pk: int) -> str:
    """Ключ книги."""
    return f"book:{pk}"


def get_book(pk: int) -> Book:
    """Книга з кешу."""
    key = book_key(pk)
    book = cache.get(key)
    if book is None:
        book = Book.objects.select_related("category").get(pk=pk)
        cache.set(key, book, settings.CACHE_TTL)
    return book


def clear_book_cache(pk: int) -> None:
    """Скинути книгу."""
    keys = [book_key(pk)]
    for fragment in FRAGMENTS:
        for code, _name in settings.LANGUAGES:
            keys.append(make_template_fragment_key(fragment, [pk, code]))
    cache.delete_many(keys)


def clear_pages_cache() -> None:
    """Скинути сторінки."""
    caches["pages"].clear()
