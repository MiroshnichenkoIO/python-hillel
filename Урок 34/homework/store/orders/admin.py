from collections.abc import Callable

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from sales.services import SaleError

from .models import Order, OrderItem
from .services import cancel_order, issue_order, pay_order, send_by_courier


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
        "payment",
        "status",
        "paid",
        "problem",
        "created_at",
    )
    list_filter = (
        "status",
        "payment",
        "paid",
        "problem",
        "pickup",
        "created_at",
    )
    list_select_related = ("pickup",)
    readonly_fields = ("status", "paid", "issued_at", "problem", "stripe_id")
    search_fields = ("first_name", "last_name", "email")
    inlines = [OrderItemInline]
    actions = ["mark_paid", "send", "deliver", "cancel", "return_money"]

    @admin.action(
        description=_("Позначити оплаченими"), permissions=["change"]
    )
    def mark_paid(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> None:
        """Оплачено."""
        for order in queryset.filter(status=Order.Status.NEW):
            pay_order(order.pk)

    def run(
        self, request: HttpRequest, orders: QuerySet[Order], service: Callable
    ) -> None:
        """Дія для кожного."""
        for order in orders:
            try:
                service(order)
            except SaleError as error:
                self.message_user(request, f"{order}: {error}", messages.ERROR)
            else:
                self.message_user(request, _("%s: готово") % order)

    @admin.action(description=_("Передати кур'єру"), permissions=["change"])
    def send(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        """Кур'єру."""
        self.run(request, queryset, send_by_courier)

    @admin.action(description=_("Позначити виданими"), permissions=["change"])
    def deliver(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        """Видано."""
        self.run(request, queryset, issue_order)

    @admin.action(
        description=_("Скасувати замовлення"), permissions=["change"]
    )
    def cancel(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        """Скасовано."""
        self.run(request, queryset, cancel_order)
        if queryset.filter(problem=True).exists():
            self.message_user(
                request, _("Поверніть гроші покупцю"), messages.WARNING
            )

    @admin.action(description=_("Гроші повернено"), permissions=["change"])
    def return_money(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> None:
        """Проблему вирішено."""
        queryset.update(problem=False)
