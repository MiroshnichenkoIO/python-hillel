from django.core.cache import cache
from django.db import connection
from django.http import HttpRequest, JsonResponse


def check_database() -> bool:
    """База даних."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return False
    return True


def check_cache() -> bool:
    """Кеш."""
    try:
        cache.set("health_check", "ok", 10)
        return cache.get("health_check") == "ok"
    except Exception:
        return False


def health(request: HttpRequest) -> JsonResponse:
    """Health check."""
    checks = {
        "database": check_database(),
        "cache": check_cache(),
    }
    healthy = all(checks.values())
    data = {
        "status": "ok" if healthy else "error",
        "checks": {
            name: "ok" if result else "error"
            for name, result in checks.items()
        },
    }
    return JsonResponse(data, status=200 if healthy else 503)
