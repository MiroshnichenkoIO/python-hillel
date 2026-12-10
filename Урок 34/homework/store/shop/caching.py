from collections.abc import Iterable
from itertools import batched

import redis
from django.conf import settings
from django.core.cache import cache, caches
from django.core.cache.utils import make_template_fragment_key

from .models import Product

FRAGMENTS = ("product_card", "product_info")


def product_key(pk: int) -> str:
    """Ключ товару."""
    return f"product:{pk}"


def get_product(pk: int) -> Product:
    """Товар з кешу."""
    key = product_key(pk)
    product = cache.get(key)
    if product is None:
        product = (
            Product.objects.online().select_related("category").get(pk=pk)
        )
        cache.set(key, product, settings.CACHE_TTL)
    return product


def clear_product_cache(pk: int) -> None:
    """Скинути товар."""
    clear_products_cache([pk])


def clear_products_cache(pks: Iterable[int]) -> None:
    """Скинути товари."""
    for part in batched(pks, 1000):
        keys = [product_key(pk) for pk in part]
        for fragment in FRAGMENTS:
            for code, _name in settings.LANGUAGES:
                keys += [
                    make_template_fragment_key(fragment, [pk, code])
                    for pk in part
                ]
        cache.delete_many(keys)


def clear_pages_cache() -> None:
    """Скинути сторінки."""
    if not settings.REDIS_URL:
        caches["pages"].clear()
        return
    client = redis.from_url(settings.REDIS_URL)
    keys = list(client.scan_iter(f"{settings.PAGES_CACHE_PREFIX}:*"))
    if keys:
        client.delete(*keys)
