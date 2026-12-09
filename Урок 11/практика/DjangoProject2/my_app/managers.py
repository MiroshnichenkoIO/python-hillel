from django.contrib.auth.base_user import BaseUserManager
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


class CustomUserManager(BaseUserManager):
    """Менеджер користувачів."""

    use_in_migrations = True

    def create_user(self, email: str, password: str | None = None,
                    **extra_fields):
        """Звичайний користувач."""
        if not email:
            raise ValueError("Email обов'язковий")
        email = self.normalize_email(email)
        extra_fields.setdefault("username", email)
        if not extra_fields.get("phone_number"):
            extra_fields["phone_number"] = None
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None,
                         **extra_fields):
        """Суперкористувач."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Суперкористувач має бути is_staff і is_superuser")
        return self.create_user(email, password, **extra_fields)
