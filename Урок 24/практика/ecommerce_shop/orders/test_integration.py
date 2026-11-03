from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product

from .models import Order


CUSTOMER = {
    'first_name': 'Ihor', 'last_name': 'M', 'email': 'i@x.com',
    'phone': '+380501234567', 'address': 'Shevchenka 1', 'city': 'Kyiv',
}


class AttrDict(dict):
    """Stripe-like object"""

    __getattr__ = dict.__getitem__


class CheckoutFlowTests(TestCase):
    """Cart to paid order"""

    @classmethod
    def setUpTestData(cls) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        cls.phone = Product.objects.create(
            category=category, name='Phone', slug='phone', sku='P-1',
            price=Decimal('199.99'), stock=5,
        )

    def test_full_flow(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 2})
        response = self.client.post(reverse('orders:order_create'), CUSTOMER)
        order = Order.objects.get()
        self.assertRedirects(response, reverse('orders:payment_process', args=[order.id]))

        session = SimpleNamespace(id='cs_test_1', url='https://checkout.stripe.test/cs_test_1')
        with patch('orders.views.stripe.checkout.Session.create', return_value=session) as create:
            response = self.client.post(reverse('orders:payment_process', args=[order.id]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], session.url)
        line = create.call_args.kwargs['line_items'][0]
        self.assertEqual((line['price_data']['unit_amount'], line['quantity']), (19999, 2))

        event = {
            'type': 'checkout.session.completed',
            'data': {'object': AttrDict(
                mode='payment', payment_status='paid', client_reference_id=str(order.id),
            )},
        }
        with patch('orders.views.stripe.Webhook.construct_event', return_value=event):
            response = self.client.post(
                reverse('orders:stripe_webhook'), data=b'{}', content_type='application/json',
                HTTP_STRIPE_SIGNATURE='t=1,v1=x',
            )
        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.phone.refresh_from_db()
        self.assertEqual((order.paid, order.status, order.stripe_id), (True, 'paid', 'cs_test_1'))
        self.assertEqual(self.phone.stock, 3)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('399.98 грн', mail.outbox[0].body)

    def test_empty_cart_redirects(self) -> None:
        response = self.client.get(reverse('orders:order_create'))
        self.assertRedirects(response, reverse('cart:cart_detail'))

    def test_stock_is_fresh_for_each_test(self) -> None:
        self.phone.stock = 0
        self.phone.save()
        self.assertEqual(Product.objects.get().stock, 0)

    def test_stock_restored_after_previous_test(self) -> None:
        self.assertEqual(Product.objects.get().stock, 5)
