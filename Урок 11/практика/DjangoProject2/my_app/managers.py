from django.db import models, transaction


class ActiveManager(models.Manager):
    """Лише активні."""

    def get_queryset(self) -> models.QuerySet:
        return super().get_queryset().filter(is_active=True)


class InsufficientStock(Exception):
    """Не вистачає."""


class WarehouseStockManager(models.Manager):
    """Залишки."""

    def reserve(self, warehouse_id: int, product_id: int, quantity: int):
        """Безпечний резерв."""
        if quantity <= 0:
            raise ValueError("quantity має бути додатним")

        with transaction.atomic():
            stock = self.select_for_update().get(
                warehouse_id=warehouse_id, product_id=product_id
            )
            available = stock.quantity - stock.reserved_quantity
            if available < quantity:
                raise InsufficientStock(f"вільно {available}, потрібно {quantity}")
            stock.reserved_quantity += quantity
            stock.save(update_fields=["reserved_quantity"])
            return stock
