"""M — Model. Опис даних мовою Django ORM: клас стає таблицею в базі."""

from django.db import models


class Book(models.Model):
    """Книга в каталозі."""

    title = models.CharField(max_length=200)
    author = models.CharField(max_length=100, default="невідомий")
    price = models.DecimalField(max_digits=8, decimal_places=2)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Налаштування моделі."""

        ordering = ["title"]

    def __str__(self) -> str:
        """Повертає назву книги для адмінки та логів."""
        return self.title
