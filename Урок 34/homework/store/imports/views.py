from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
)
from django.db.models import QuerySet
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.views.generic import DetailView, FormView, ListView

from .forms import UploadForm
from .services import get_batches, receive_batch
from .tasks import process_source

MAX_ERRORS = 100


class ImportAccessMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Доступ до імпорту."""

    permission_required = "imports.add_importbatch"

    def get_queryset(self) -> QuerySet:
        """Пакети."""
        return get_batches()


class BatchListView(ImportAccessMixin, ListView):
    """Журнал пакетів."""

    paginate_by = 20


class BatchDetailView(ImportAccessMixin, DetailView):
    """Сторінка пакета."""

    def get_context_data(self, **kwargs) -> dict:
        """Помилки."""
        context = super().get_context_data(**kwargs)
        context["errors"] = self.object.errors.all()[:MAX_ERRORS]
        return context


class UploadView(ImportAccessMixin, FormView):
    """Завантаження файлу."""

    form_class = UploadForm
    template_name = "imports/upload.html"

    def form_valid(self, form: UploadForm) -> HttpResponse:
        """Прийняти файл."""
        batch, created = receive_batch(
            form.cleaned_data["batch"], self.request.user
        )
        if created:
            process_source.delay(batch.source)
            messages.success(self.request, _("Файл прийнято"))
        else:
            messages.info(self.request, _("Цей пакет уже завантажували"))
        return redirect(batch)
