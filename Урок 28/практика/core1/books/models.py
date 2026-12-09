from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.contrib.auth.models import User
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Назва")
    description = models.TextField(blank=True, verbose_name="Опис")

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=100, verbose_name="Назва")
    author = models.CharField(max_length=100, verbose_name="Автор")
    description = models.TextField(blank=True, verbose_name="Опис")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Ціна")
    published_date = models.DateTimeField(verbose_name="Дата публікації")
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        related_name='books',
        null=True,
        blank=True,
        verbose_name="Категорія"
    )
    owner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='books',
        null=True,
        blank=True,
        verbose_name="Власник"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")
    discount = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name="Знижка, %",
    )

    def __str__(self):
        return f"{self.title} - {self.author}"

    @property
    def final_price(self) -> Decimal:
        """Ціна зі знижкою."""
        return (self.price * (100 - self.discount) / 100).quantize(Decimal("0.01"))


class Review(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews', verbose_name='Книга')
    author_name = models.CharField(max_length=100, verbose_name="review author")
    text = models.TextField(blank=True, verbose_name="review text")
    rating = models.PositiveIntegerField(verbose_name="Rating (1-5)")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.author_name} for {self.book.title}"
