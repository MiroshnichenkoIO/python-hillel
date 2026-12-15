from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
)
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView, ListView

from .models import Receipt, Shift
from .services import get_totals, retry_receipt
from .tasks import register_one


class StaffMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Лише персонал."""

    permission_required = "receipts.view_receipt"


class BaseJournalView(StaffMixin, ListView):
    """Журнал."""

    paginate_by = 30


class ReceiptListView(BaseJournalView):
    """Журнал чеків."""

    model = Receipt

    def get_queryset(self) -> QuerySet[Receipt]:
        """Відбір за станом."""
        receipts = super().get_queryset().select_related("register")
        status = self.request.GET.get("status")
        return receipts.filter(status=status) if status else receipts

    def get_context_data(self, **kwargs) -> dict:
        """Стани."""
        return super().get_context_data(
            statuses=Receipt.Status.choices,
            status=self.request.GET.get("status", ""),
            **kwargs,
        )


class ShiftListView(BaseJournalView):
    """Журнал змін."""

    queryset = Shift.objects.select_related("register")


class ReceiptDetailView(StaffMixin, DetailView):
    """Чек."""

    model = Receipt


class PublicReceiptView(DetailView):
    """Чек для покупця."""

    queryset = Receipt.objects.filter(status=Receipt.Status.DONE)
    slug_field = "key"
    slug_url_kwarg = "key"
    template_name = "receipts/public_receipt.html"


class ShiftDetailView(StaffMixin, DetailView):
    """Z-звіт."""

    model = Shift

    def get_context_data(self, **kwargs) -> dict:
        """Підсумки."""
        return super().get_context_data(
            totals=get_totals(self.object), **kwargs
        )


class ReceiptRetryView(StaffMixin, View):
    """Повторити чек."""

    permission_required = "receipts.change_receipt"

    def post(self, request: HttpRequest, pk: int) -> HttpResponseRedirect:
        """Знову в чергу."""
        receipt = get_object_or_404(Receipt, pk=pk)
        retry_receipt(receipt)
        register_one.delay(receipt.pk)
        messages.success(request, _("Чек знову в черзі"))
        return redirect("receipts:receipt_detail", pk=pk)
