import importlib
from unittest.mock import patch

import pytest
from django.urls import resolve, reverse
from django.views.static import serve


@pytest.mark.django_db
def test_health_ok(client) -> None:
    """Все працює."""
    response = client.get(reverse("health"))
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": "ok", "cache": "ok"},
    }


@pytest.mark.django_db
def test_health_database_down(client) -> None:
    """База впала."""
    with patch("config.views.connection.cursor", side_effect=Exception):
        response = client.get(reverse("health"))
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "error"


@pytest.mark.django_db
def test_health_cache_down(client) -> None:
    """Кеш впав."""
    with patch("config.views.cache.set", side_effect=Exception):
        response = client.get(reverse("health"))
    assert response.status_code == 503
    assert response.json()["checks"]["cache"] == "error"


def test_production_settings(monkeypatch) -> None:
    """Прод-налаштування."""
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("ALLOWED_HOSTS", "store.example.com")
    monkeypatch.setenv("USE_HTTPS", "true")
    monkeypatch.delenv("SECURE_HSTS_SECONDS", raising=False)
    production = importlib.import_module("config.settings.production")
    production = importlib.reload(production)
    assert production.DEBUG is False
    assert production.SECURE_SSL_REDIRECT is True
    assert production.SESSION_COOKIE_SECURE is True
    assert production.CSRF_COOKIE_SECURE is True
    assert production.SECURE_HSTS_SECONDS == 3600
    assert "store.example.com" in production.ALLOWED_HOSTS
    assert "debug_toolbar" not in production.INSTALLED_APPS


def test_production_railway_hosts(monkeypatch) -> None:
    """Railway."""
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "store.up.railway.app")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
    production = importlib.import_module("config.settings.production")
    production = importlib.reload(production)
    assert "store.up.railway.app" in production.ALLOWED_HOSTS
    assert "healthcheck.railway.app" in production.ALLOWED_HOSTS
    assert production.CSRF_TRUSTED_ORIGINS == ["https://store.up.railway.app"]


def test_media() -> None:
    """Адреса фото."""
    match = resolve("/media/products/cat.webp")
    assert match.func is serve
    assert match.kwargs["path"] == "products/cat.webp"
