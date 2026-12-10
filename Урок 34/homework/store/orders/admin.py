from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from .models import Order, OrderItem
from .services import pay_order


class OrderItemInline(admin.TabularInline):
    """Рядки замовлення."""

    model = OrderItem
    raw_id_fields = ("product",)
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Адмінка замовлень."""

    list_display = (
        "id",
        "first_name",
        "last_name",
        "email",
        "pickup",
        "paid",
        "issued_at",
        "problem",
        "created_at",
    )
    list_filter = ("paid", "problem", "pickup", "created_at")
    readonly_fields = ("paid", "issued_at", "problem")
    search_fields = ("first_name", "last_name", "email")
    inlines = [OrderItemInline]
    actions = ["mark_paid"]

    @admin.action(
        description=_("Позначити оплаченими"), permissions=["change"]
    )
    def mark_paid(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> None:
        """Оплачено."""
        for order in queryset.filter(paid=False):
            pay_order(order.pk)
