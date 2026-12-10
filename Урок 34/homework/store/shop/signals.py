from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .caching import (
    clear_pages_cache,
    clear_product_cache,
    clear_products_cache,
)
from .models import Category, Price, Product, Stock, Warehouse


@receiver([post_save, post_delete], sender=Product)
def product_changed(sender, instance: Product, **kwargs) -> None:
    """Товар змінився."""
    clear_product_cache(instance.pk)
    clear_pages_cache()


@receiver([post_save, post_delete], sender=Price)
@receiver([post_save, post_delete], sender=Stock)
def price_or_stock_changed(sender, instance: Price | Stock, **kwargs) -> None:
    """Ціна або залишок."""
    clear_product_cache(instance.product_id)
    clear_pages_cache()


@receiver([post_save, post_delete], sender=Category)
def category_changed(sender, instance: Category, **kwargs) -> None:
    """Категорія змінилась."""
    clear_products_cache(instance.products.values_list("pk", flat=True))
    clear_pages_cache()


@receiver([post_save, post_delete], sender=Warehouse)
def warehouse_changed(sender, instance: Warehouse, **kwargs) -> None:
    """Склад змінився."""
    clear_products_cache(Product.objects.values_list("pk", flat=True))
    clear_pages_cache()
