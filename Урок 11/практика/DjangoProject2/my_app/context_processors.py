import datetime

from django.conf import settings
from django.http import HttpRequest
from django.utils import timezone


def current_year(request: HttpRequest) -> dict:
    """Поточний рік."""
    return {"current_year": timezone.localdate().year}


def site_settings(request: HttpRequest) -> dict:
    """Дані сайту."""
    return {
        "SITE_NAME": settings.SITE_NAME,
        "CURRENT_YEAR": datetime.date.today().year,
    }
