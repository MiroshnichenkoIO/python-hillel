import datetime
import logging
import time

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.utils import timezone

logger = logging.getLogger("my_app.actions")


def request_label(request: HttpRequest) -> str:
    """Підпис запиту."""
    user = request.user
    name = user.username if user.is_authenticated else "anonymous"
    return f"{name} | {request.method} {request.path}"


class ActionLoggingMixin:
    """Журнал дій."""

    action_name = ""

    def dispatch(
        self, request: HttpRequest, *args, **kwargs
    ) -> HttpResponse:
        label = request_label(request)
        action = self.action_name or self.__class__.__name__
        started = time.perf_counter()
        try:
            response = super().dispatch(request, *args, **kwargs)
        except Http404:
            logger.warning("%s | %s | 404", label, action)
            raise
        except PermissionDenied:
            logger.warning("%s | %s | 403", label, action)
            raise
        except Exception:
            logger.exception("%s | %s | помилка", label, action)
            raise
        ms = (time.perf_counter() - started) * 1000
        status = response.status_code
        level = logging.WARNING if status >= 400 else logging.INFO
        logger.log(level, "%s | %s | %s | %.0f ms", label, action, status, ms)
        return response


class NightWorkMixin:
    """Нічний вхід."""

    night_start = datetime.time(22, 0)
    night_end = datetime.time(7, 0)
    night_message = "Увага неробочий час (з 22:00 до 07:00)."

    def is_night(self, now: datetime.time) -> bool:
        return now >= self.night_start or now < self.night_end

    def dispatch(
        self, request: HttpRequest, *args, **kwargs
    ) -> HttpResponse:
        now = timezone.localtime().time()
        if self.is_night(now):
            logger.warning(
                "%s | нічний перегляд | %s",
                request_label(request), now.strftime("%H:%M"),
            )
            messages.warning(request, self.night_message)
        return super().dispatch(request, *args, **kwargs)


class OwnerQuerysetMixin:
    """Свої записи."""

    owner_field = "author"

    def get_queryset(self) -> QuerySet:
        owner = {self.owner_field: self.request.user}
        return super().get_queryset().filter(**owner)


class AuthorFormMixin:
    """Автор."""

    owner_field = "author"

    def form_valid(self, form) -> HttpResponse:
        setattr(form.instance, self.owner_field, self.request.user)
        return super().form_valid(form)


class PageTitleMixin:
    """Заголовок."""

    page_title = ""

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        return context
