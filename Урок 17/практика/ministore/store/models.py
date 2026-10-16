from django.db import models


class Category(models.Model):
    """Category model"""

    name = models.CharField(max_length=100, unique=True, verbose_name='Category Name')
    slug = models.SlugField(max_length=120, unique=True, verbose_name='Category Slug')
    description = models.TextField(blank=True, verbose_name='Category Description')

    class Meta:
        ordering = ['name']
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Product(models.Model):
    """Product model"""

    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='Category', related_name='products')
    name = models.CharField(max_length=100, unique=True, verbose_name='Product Name')
    slug = models.SlugField(max_length=120, unique=True, verbose_name='Product Slug')
    description = models.TextField(blank=True, verbose_name='Product Description')
    price = models.DecimalField(decimal_places=2, max_digits=10, verbose_name='Product Price')
    stock = models.PositiveIntegerField(default=0, verbose_name='Product Stock')
    is_active = models.BooleanField(default=True, verbose_name='Product Active')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Product Created')

    class Meta:
        ordering = ['name']
        verbose_name = 'Товар'
        verbose_name_plural = 'Товари'
        indexes = [
            models.Index(
                fields=['is_active', 'name'],
                name='product_active_name_idx',
            ),
        ]

    def __str__(self):
        return self.name


class Review(models.Model):
    """Review model"""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name='Product', related_name='reviews')
    author = models.CharField(max_length=100, verbose_name='Author')
    rating = models.PositiveSmallIntegerField(choices=[
        (1, "1 - Дуже погано"),
        (2, "2 - Погано"),
        (3, "3 - Задовільно"),
        (4, "4 - Добре"),
        (5, "5 - Відмінно"),
    ],
    verbose_name='Review')
    text = models.TextField(blank=True, verbose_name='Review')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Review Created')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Відгук'
        verbose_name_plural = 'Відгуки'

    def __str__(self):
        return f'{self.author}: {self.text}'
