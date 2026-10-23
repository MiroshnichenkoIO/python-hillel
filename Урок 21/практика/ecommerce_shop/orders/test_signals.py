from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from catalog.models import Category, Product

from .models import Order, OrderItem


class SignalsTests(TestCase):
    def setUp(self) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        self.product = Product.objects.create(
            category=category, name='Phone', slug='phone', sku='P-1', price=Decimal('10500.00'), stock=12,
        )
        self.user = get_user_model().objects.create_user('testbuyer', email='buyer@example.com')

    def test_profile_created_automatically(self) -> None:
        self.assertTrue(hasattr(self.user, 'customer_profile'))

    def test_stock_decreases_and_order_cost(self) -> None:
        order = Order.objects.create(
            customer=self.user.customer_profile, first_name='Іван', last_name='Франко',
            email='buyer@example.com', phone='+380971112233', address='вул. Шевченка, 1', city='Львів',
        )
        buy_quantity = 2
        OrderItem.objects.create(order=order, product=self.product, price=self.product.price, quantity=buy_quantity)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 12 - buy_quantity)
        self.assertEqual(order.get_global_cost(), Decimal('21000.00'))
        self.assertEqual(self.user.customer_profile.customer.count(), 1)
