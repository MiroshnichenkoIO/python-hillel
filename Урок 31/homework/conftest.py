import pytest
from django.core.cache import caches


@pytest.fixture(autouse=True)
def clear_caches() -> None:
    """Чистий кеш."""
    for name in ("default", "pages"):
        caches[name].clear()
