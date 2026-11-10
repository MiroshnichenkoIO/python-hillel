from django.db import models


class Book(models.Model):
    title = models.CharField(max_length=100, verbose_name="Назва")
    author = models.CharField(max_length=100, verbose_name="Автор")
    description = models.TextField(blank=True, verbose_name="Опис")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Ціна")
    published_date = models.DateTimeField(verbose_name="Дата публікації")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")
