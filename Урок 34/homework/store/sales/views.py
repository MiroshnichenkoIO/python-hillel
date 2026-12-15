from datetime import timedelta

from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
)
from django.forms import Form
from django.utils import timezone
from django.views.generic import TemplateView

from orders.models import Order
from shop.services import get_online_warehouse

from .forms import PeriodForm, WarehouseForm
from .reports import (
    ZERO,
    get_days,
    get_order_statuses,
    get_payments,
    get_period_sales,
    get_stocks,
    get_top_products,
    get_totals,
)

DEFAULT_DAYS = 6


class BaseReportView(
    LoginRequiredMixin, PermissionRequiredMixin, TemplateView
):
    """Спільне для звітів."""

    permission_required = "sales.view_sale"
    form_class = PeriodForm

    def get_initial(self) -> dict:
        """Останній тиждень."""
        today = timezone.localdate()
        return {"start": today - timedelta(days=DEFAULT_DAYS), "end": today}

    def get_report(self, data: dict) -> dict:
        """Дані звіту."""
        raise NotImplementedError

    def get_context_data(self, **kwargs) -> dict:
        """Відбір і дані."""
        form: Form = self.form_class(self.request.GET or self.get_initial())
        report = self.get_report(form.cleaned_data) if form.is_valid() else {}
        return super().get_context_data(form=form, **report, **kwargs)


class SalesReportView(BaseReportView):
    """Звіт «каса / сайт»."""

    template_name = "sales/report.html"

    def get_report(self, data: dict) -> dict:
        """Дні, оплати, товари."""
        sales = get_period_sales(**data)
        days = get_days(sales)
        return {
            "days": days,
            "totals": get_totals(days),
            "payments": get_payments(sales),
            "products": get_top_products(sales),
        }


class StockReportView(BaseReportView):
    """Залишки."""

    template_name = "sales/stock_report.html"
    form_class = WarehouseForm

    def get_initial(self) -> dict:
        """Склад сайту."""
        return {"warehouse": get_online_warehouse().pk}

    def get_report(self, data: dict) -> dict:
        """Товари складу."""
        stocks = get_stocks(**data)
        return {
            "stocks": stocks,
            "total": sum((row["cost"] for row in stocks), ZERO),
        }


class OrdersReportView(BaseReportView):
    """Замовлення сайту."""

    template_name = "sales/orders_report.html"

    def get_report(self, data: dict) -> dict:
        """Статуси і список."""
        orders = (
            Order.objects.filter(
                created_at__date__gte=data["start"],
                created_at__date__lte=data["end"],
            )
            .select_related("pickup")
            .prefetch_related("items")
        )
        return {"orders": orders, "statuses": get_order_statuses(orders)}
