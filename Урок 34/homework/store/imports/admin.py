from django.contrib import admin
from django.http import HttpRequest

from .models import ImportBatch, RowError


class ReadOnlyMixin:
    """Лише перегляд."""

    def has_add_permission(self, request: HttpRequest, obj=None) -> bool:
        """Без додавання."""
        return False

    def has_change_permission(self, request: HttpRequest, obj=None) -> bool:
        """Без змін."""
        return False


class RowErrorInline(ReadOnlyMixin, admin.TabularInline):
    """Помилки рядків."""

    model = RowError
    extra = 0


@admin.register(ImportBatch)
class ImportBatchAdmin(ReadOnlyMixin, admin.ModelAdmin):
    """Адмінка пакетів."""

    list_display = ("batch_id", "source", "mode", "status", "created_at")
    list_filter = ("status", "source")
    exclude = ("payload",)
    inlines = [RowErrorInline]
