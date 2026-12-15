from django.contrib import admin
from django.http import HttpRequest

from .models import (
    CashOperation,
    CashRegister,
    FiscalAttempt,
    Receipt,
    ReceiptLine,
    ReceiptPayment,
    Shift,
)


class ReadOnlyMixin:
    """Лише перегляд."""

    def has_add_permission(self, request: HttpRequest, obj=None) -> bool:
        """Без додавання."""
        return False

    def has_change_permission(self, request: HttpRequest, obj=None) -> bool:
        """Без змін."""
        return False

    def has_delete_permission(self, request: HttpRequest, obj=None) -> bool:
        """Без видалення."""
        return False


class ReceiptLineInline(ReadOnlyMixin, admin.TabularInline):
    """Рядки."""

    model = ReceiptLine


class ReceiptPaymentInline(ReadOnlyMixin, admin.TabularInline):
    """Оплати."""

    model = ReceiptPayment


class FiscalAttemptInline(ReadOnlyMixin, admin.TabularInline):
    """Звернення."""

    model = FiscalAttempt
    readonly_fields = ("created_at",)


@admin.register(CashRegister)
class CashRegisterAdmin(admin.ModelAdmin):
    """Адмінка кас."""

    list_display = ("code", "name", "provider", "auto_shift")


class CashOperationInline(ReadOnlyMixin, admin.TabularInline):
    """Готівка."""

    model = CashOperation


@admin.register(Shift)
class ShiftAdmin(ReadOnlyMixin, admin.ModelAdmin):
    """Адмінка змін."""

    list_display = ("id", "register", "cashier", "opened_at", "closed_at")
    list_filter = ("register",)
    inlines = [CashOperationInline]


@admin.register(Receipt)
class ReceiptAdmin(ReadOnlyMixin, admin.ModelAdmin):
    """Адмінка чеків."""

    list_display = (
        "number",
        "kind",
        "register",
        "total",
        "status",
        "fiscal_number",
        "created_at",
    )
    list_filter = ("status", "kind", "register")
    list_select_related = ("register",)
    search_fields = ("number", "fiscal_number")
    inlines = [ReceiptLineInline, ReceiptPaymentInline, FiscalAttemptInline]
