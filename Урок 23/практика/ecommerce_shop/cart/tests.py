from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product


class CartDetailTests(TestCase):
    """Cart page"""

    def test_empty_cart(self) -> None:
        response = self.client.get(reverse('cart:cart_detail'))
        self.assertTemplateUsed(response, 'cart/detail.html')
        self.assertContains(response, 'Ваш кошик наразі порожній')
        self.assertNotContains(response, 'Оформити замовлення')

    def test_cart_with_product(self) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        product = Product.objects.create(
            category=category, name='Phone', slug='phone', price=Decimal('100.00'), stock=5,
        )
        self.client.post(reverse('cart:cart_add', args=[product.id]), {'quantity': 2, 'override': False})
        response = self.client.get(reverse('cart:cart_detail'))
        self.assertContains(response, 'Phone')
        self.assertContains(response, 'Оформити замовлення')
        self.assertContains(response, '200,00 грн')
        self.assertNotContains(response, 'Ваш кошик наразі порожній')
