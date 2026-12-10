from datetime import timedelta

from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
)
from django.utils import timezone
from django.views.generic import TemplateView

from .forms import PeriodForm
from .reports import get_days, get_period_sales, get_top_products, get_totals

DEFAULT_DAYS = 6


class SalesReportView(
    LoginRequiredMixin, PermissionRequiredMixin, TemplateView
):
    """Звіт «каса / сайт»."""

    permission_required = "sales.view_sale"
    template_name = "sales/report.html"

    def get_context_data(self, **kwargs) -> dict:
        """Період і підсумки."""
        today = timezone.localdate()
        period = {"start": today - timedelta(days=DEFAULT_DAYS), "end": today}
        form = PeriodForm(self.request.GET or period)
        days, products = [], []
        if form.is_valid():
            sales = get_period_sales(**form.cleaned_data)
            days = get_days(sales)
            products = get_top_products(sales)
        return super().get_context_data(
            form=form,
            days=days,
            totals=get_totals(days),
            products=products,
            **kwargs,
        )
