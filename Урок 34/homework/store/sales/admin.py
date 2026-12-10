from django.contrib import admin
from django.http import HttpRequest

from imports.admin import ReadOnlyMixin

from .models import Sale, SaleLine, SalePayment


class SaleLineInline(ReadOnlyMixin, admin.TabularInline):
    """Рядки."""

    model = SaleLine
    fields = ("product", "quantity", "price")
    extra = 0


class SalePaymentInline(ReadOnlyMixin, admin.TabularInline):
    """Оплати."""

    model = SalePayment
    extra = 0


@admin.register(Sale)
class SaleAdmin(ReadOnlyMixin, admin.ModelAdmin):
    """Адмінка продажів."""

    list_display = (
        "id",
        "kind",
        "channel",
        "warehouse",
        "cashier",
        "total",
        "fiscal_status",
        "fiscal_number",
        "created_at",
    )
    list_filter = (
        "fiscal_status",
        "kind",
        "channel",
        "warehouse",
        "created_at",
    )
    list_select_related = ("warehouse", "cashier")
    inlines = [SaleLineInline, SalePaymentInline]

    def has_delete_permission(self, request: HttpRequest, obj=None) -> bool:
        """Без видалення."""
        return False
