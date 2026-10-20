from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class Category(models.Model):
    """Category model"""

    name = models.CharField(max_length=100, verbose_name='Category Name')
    slug = models.SlugField(max_length=100, verbose_name='Category Slug')
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True,
        related_name='children', verbose_name='Parent Category',
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'Категорія'
        verbose_name_plural = 'Категорії'

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse('catalog:product_list_by_category', args=[self.slug])


class Product(models.Model):
    """Product model"""

    category = models.ForeignKey(
        Category, related_name='products', on_delete=models.CASCADE, verbose_name='Категорія',
    )
    name = models.CharField(max_length=200, verbose_name='Назва товару')
    slug = models.SlugField(max_length=200, db_index=True, verbose_name='URL-slug')
    sku = models.CharField(max_length=50, unique=True, verbose_name='Артикул (SKU)')
    image = models.ImageField(upload_to='products/%Y/%m/%d', blank=True, verbose_name='Зображення')
    description = models.TextField(blank=True, verbose_name='Опис')
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self) -> str:
        return self.name
