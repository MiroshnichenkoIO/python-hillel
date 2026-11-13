from django.contrib import admin
from .models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """Товари."""
    list_display = (
        "name", "price", "quantity", "is_available", "created_at"
    )
    search_fields = ("name", "description")
    list_filter = ("is_available", "created_at")
