from decimal import Decimal

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from .models import (
    Barcode,
    Category,
    Price,
    PriceType,
    Product,
    Stock,
    Warehouse,
)
from .services import set_online_warehouse


class BarcodeInline(admin.TabularInline):
    """Штрихкоди."""

    model = Barcode
    extra = 0


class PriceInline(admin.TabularInline):
    """Ціни."""

    model = Price
    extra = 0


class StockInline(admin.TabularInline):
    """Залишки."""

    model = Stock
    extra = 0


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Адмінка категорій."""

    list_display = ("name", "parent", "slug", "source")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(PriceType)
class PriceTypeAdmin(admin.ModelAdmin):
    """Адмінка типів цін."""

    list_display = ("name", "currency", "vat_included")


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    """Адмінка складів."""

    list_display = ("code", "name", "city", "price_type", "is_online")
    actions = ["make_online"]

    @admin.action(description=_("Зробити складом сайту"))
    def make_online(
        self, request: HttpRequest, warehouses: QuerySet[Warehouse]
    ) -> None:
        """Склад сайту."""
        if warehouses.count() != 1:
            self.message_user(request, _("Оберіть один склад"), messages.ERROR)
            return
        set_online_warehouse(warehouses.get())
        self.message_user(request, _("Склад сайту змінено"))


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """Адмінка товарів."""

    list_display = ("name", "sku", "brand", "category", "price", "stock")
    list_filter = ("category", "active")
    search_fields = ("name", "brand", "sku", "barcodes__code")
    inlines = [BarcodeInline, PriceInline, StockInline]

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        """З цінами."""
        return super().get_queryset(request).with_prices()

    @admin.display(description=_("ціна"), ordering="price")
    def price(self, product: Product) -> Decimal | None:
        """Ціна."""
        return product.price

    @admin.display(description=_("залишок"), ordering="stock")
    def stock(self, product: Product) -> Decimal:
        """Залишок."""
        return product.stock
