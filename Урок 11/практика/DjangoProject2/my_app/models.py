from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import ActiveManager, CustomUserManager, WarehouseStockManager


class Student(models.Model):
    """Студент."""

    name = models.CharField(max_length=100)
    age = models.PositiveIntegerField()
    email = models.EmailField(unique=True, blank=True)
    enrolled_at = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return self.name


class Category(models.Model):
    """Категорія."""

    name = models.CharField("назва", max_length=50, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "категорія"
        verbose_name_plural = "категорії"

    def __str__(self) -> str:
        return self.name


class Course(models.Model):
    """Курс."""

    class Level(models.TextChoices):
        BEGINNER = "BEGINNER", "Початковий"
        MIDDLE = "MIDDLE", "Середній"
        ADVANCED = "ADVANCED", "Просунутий"

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        related_name="courses",
        verbose_name="категорія",
        null=True,
        blank=True,
    )
    title = models.CharField("назва", max_length=200)
    slug = models.SlugField(
        "адреса", max_length=200, unique=True, help_text="Частина URL: django-bazovyi"
    )
    description = models.TextField("опис", blank=True)
    price = models.DecimalField("ціна", max_digits=10, decimal_places=2)
    level = models.CharField(
        "рівень", max_length=20, choices=Level.choices, default=Level.BEGINNER
    )
    is_published = models.BooleanField(
        "опубліковано", default=False, help_text="Показувати курс на сайті"
    )

    class Meta:
        ordering = ["title"]
        verbose_name = "курс"
        verbose_name_plural = "курси"

    def __str__(self) -> str:
        return f"{self.title} ({self.get_level_display()})"

    @property
    def total_minutes(self) -> int:
        """Тривалість."""
        return sum(lesson.duration_minutes for lesson in self.lessons.all())


class Lesson(models.Model):
    """Урок."""

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="lessons", verbose_name="курс"
    )
    title = models.CharField("назва", max_length=200)
    order = models.PositiveIntegerField("порядок", default=1)
    duration_minutes = models.PositiveIntegerField("тривалість, хв", default=60)
    is_free = models.BooleanField("безкоштовний", default=False)

    class Meta:
        ordering = ["course", "order"]
        unique_together = ["course", "order"]
        verbose_name = "урок"
        verbose_name_plural = "уроки"

    def __str__(self) -> str:
        return f"{self.order}. {self.title}"


class Warehouse(models.Model):
    """Склад."""

    name = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    objects = models.Manager()
    active_objects = ActiveManager()

    def __str__(self):
        return f"{self.name} ({self.city})"


class Product(models.Model):
    """Товар."""

    sku = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=200)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    objects = models.Manager()
    active_objects = ActiveManager()

    def __str__(self):
        return f"{self.sku} — {self.title}"


class WarehouseStock(models.Model):
    """Залишок товару на складі."""

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name="stocks"
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="stocks"
    )
    quantity = models.IntegerField(default=0)
    reserved_quantity = models.IntegerField(default=0)

    objects = WarehouseStockManager()

    @property
    def available(self) -> int:
        """Вільний залишок."""
        return self.quantity - self.reserved_quantity

    def __str__(self):
        return f"{self.product.title} на {self.warehouse.name}: {self.quantity}"


class Order(models.Model):
    """Замовлення."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Очікує"
        PROCESSING = "PROCESSING", "В обробці"
        SHIPPED = "SHIPPED", "Відвантажено"
        CANCELLED = "CANCELLED", "Скасовано"

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name="orders"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )

    def __str__(self):
        return f"№{self.pk} — {self.warehouse.name}, {self.get_status_display()}"


class OrderItem(models.Model):
    """Рядок замовлення."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="order_items"
    )
    quantity = models.PositiveIntegerField(default=1)
    price_at_order = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.product.title} × {self.quantity}"


class Book(models.Model):
    """Книга."""

    title = models.CharField("назва", max_length=200)
    author = models.CharField("автор", max_length=100)
    published_year = models.PositiveSmallIntegerField("рік видання")
    price = models.DecimalField("ціна", max_digits=10, decimal_places=2, default=0)
    description = models.TextField("опис", blank=True)

    class Meta:
        verbose_name = "книга"
        verbose_name_plural = "книги"

    def __str__(self) -> str:
        return self.title


class Article(models.Model):
    """Стаття."""

    title = models.CharField("заголовок", max_length=200)
    content = models.TextField("текст", blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="articles",
        verbose_name="автор",
    )
    created_at = models.DateTimeField("створено", auto_now_add=True)

    class Meta:
        verbose_name = "стаття"
        verbose_name_plural = "статті"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class CustomUser(AbstractUser):
    """Користувач."""

    email = models.EmailField(verbose_name='Email', max_length=100, unique=True)
    phone_number = models.CharField(
        verbose_name='Phone number',
        max_length=20,
        unique=True,
        blank=True,
        null=True,
    )
    is_verified = models.BooleanField(default=False, verbose_name='Verified')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['phone_number']

    objects = CustomUserManager()

    def __str__(self) -> str:
        return self.email
