from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product

from .models import Order, OrderItem


class ProcessTemplateTests(TestCase):
    """Process page"""

    def test_total_shown(self) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        product = Product.objects.create(
            category=category, name='Phone', slug='phone', price=Decimal('10500.00'), stock=5,
        )
        order = Order.objects.create(
            first_name='Ivan', last_name='Petrenko', email='ivan@example.com',
            phone='0501234567', address='Shevchenka 1', city='Kyiv',
        )
        OrderItem.objects.create(order=order, product=product, price=Decimal('10500.00'), quantity=2)
        response = self.client.get(reverse('orders:payment_process', args=[order.id]))
        self.assertContains(response, '<strong>21000,00 грн</strong>', html=True)
