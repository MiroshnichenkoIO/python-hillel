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
    avatar = models.ImageField(verbose_name="Avatar", upload_to="customers/avatars/%Y", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')

    class Meta:
        verbose_name = 'Customer Profile'
        verbose_name_plural = 'Customer Profiles'

    def __str__(self) -> str:
        return f'{self.first_name} {self.last_name} ({self.email})'


class Order(models.Model):
    """Order model"""

    STATUS_CHOICES = (
        ('created', 'Created'),
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('shipped', 'Shipped'),
        ('completed', 'Completed'),
        ('canceled', 'Canceled'),
    )

    customer = models.ForeignKey(
        Customer, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='customer', verbose_name='Customer',
    )

    first_name = models.CharField(max_length=50, verbose_name='First Name')
    last_name = models.CharField(max_length=50, verbose_name='Last Name')
    email = models.EmailField(max_length=50, verbose_name='Email')
    phone = models.CharField(max_length=20, verbose_name='Phone')
    address = models.CharField(max_length=100, verbose_name='Address')
    city = models.CharField(max_length=50, verbose_name='City')
    stripe_id = models.CharField(max_length=250, blank=True, verbose_name='Stripe ID')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created at')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Updated at')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='created', verbose_name='Status')
    paid = models.BooleanField(default=False, verbose_name='Paid')
    payment_id = models.CharField(max_length=64, unique=True, null=True, blank=True, verbose_name='Payment ID')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Замовлення'
        verbose_name_plural = 'Замовлення'

    def __str__(self) -> str:
        return f'Замовлення №{self.id}'

    def get_global_cost(self) -> Decimal:
        return sum((item.get_cost() for item in self.items.all()), Decimal('0'))


class OrderItem(models.Model):
    """OrderItem model"""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, verbose_name='Order', related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name='Product', related_name='order_items')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Price')
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)], verbose_name='Quantity')

    class Meta:
        verbose_name = 'Елемент замовлення'
        verbose_name_plural = 'Елементи замовлення'

    def __str__(self) -> str:
        return f'Товар №{self.product.id} у замовленні №{self.order_id}'

    def get_cost(self) -> Decimal:
        return self.price * self.quantity
