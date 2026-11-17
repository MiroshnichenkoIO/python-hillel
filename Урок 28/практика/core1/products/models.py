from django.db import models


class Product(models.Model):
    """Товар."""
    name = models.CharField(max_length=150, verbose_name="Назва")
    description = models.TextField(blank=True, verbose_name="Опис")
    price = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Ціна"
    )
    quantity = models.PositiveIntegerField(
        default=0, verbose_name="Кількість"
    )
    is_available = models.BooleanField(
        default=True, verbose_name="В наявності"
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата створення"
    )

    def __str__(self) -> str:
        """Назва."""
        return self.name
