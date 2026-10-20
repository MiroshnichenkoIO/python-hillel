from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from catalog.models import Product


class Customer(models.Model):
    """Customer model"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='customer_profile',
        null=True, blank=True, verbose_name='Customer Profile',
    )
    first_name = models.CharField(max_length=50, verbose_name='First Name')
    last_name = models.CharField(max_length=50, verbose_name='Last Name')
    email = models.EmailField(max_length=50, verbose_name='Email')
    phone = models.CharField(max_length=20, verbose_name='Phone')
    address = models.CharField(max_length=100, verbose_name='Address')
    city = models.CharField(max_length=50, verbose_name='City')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')

    class Meta:
        verbose_name = 'Customer Profile'
        verbose_name_plural = 'Customer Profiles'

    def __str__(self) -> str:
        return f'{self.first_name} {self.last_name} ({self.email})'


class Order(models.Model):
    """Order model"""

    class Status(models.TextChoices):
        NEW = 'new', 'Нове'
        PAID = 'paid', 'Оплачене'
        SHIPPED = 'shipped', 'Відправлене'
        CANCELLED = 'cancelled', 'Скасоване'

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, verbose_name='Customer Profile')
    status = models.CharField(max_length=10, choices=Status, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'Order #{self.pk}'

    def total(self) -> Decimal:
        return sum((item.subtotal() for item in self.items.all()), Decimal('0'))


class OrderItem(models.Model):
    """OrderItem model"""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='order_items')
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    def subtotal(self) -> Decimal:
        return self.price * self.quantity
