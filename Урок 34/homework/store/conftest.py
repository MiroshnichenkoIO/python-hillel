import pytest
from django.core.cache import caches


@pytest.fixture(autouse=True)
def clear_caches() -> None:
    """Чистий кеш."""
    for name in ("default", "pages"):
        caches[name].clear()


@pytest.fixture(autouse=True)
def media(settings, tmp_path) -> None:
    """Тимчасові файли."""
    settings.MEDIA_ROOT = tmp_path
