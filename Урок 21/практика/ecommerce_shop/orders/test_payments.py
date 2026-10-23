from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product

from .models import Order, OrderItem
from .payments import (
    InvalidSignatureError, PaymentNotAllowedError, build_event, handle_event, sign, start_payment,
)


class PaymentTests(TestCase):
    def setUp(self) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        self.product = Product.objects.create(
            category=category, name='Phone', slug='phone', sku='P-1', price=Decimal('100.00'), stock=10,
        )
        self.order = Order.objects.create(
            first_name='I', last_name='M', email='i@x.com', phone='1', address='a', city='c',
        )
        OrderItem.objects.create(order=self.order, product=self.product, price=Decimal('100.00'), quantity=2)

    def event(self, status: str = 'success', amount: str = '200.00') -> bytes:
        return build_event(self.order.payment_id, status, Decimal(amount))

    def test_start_payment_sets_pending(self) -> None:
        payment_id = start_payment(self.order.pk)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'pending')
        self.assertEqual(self.order.payment_id, payment_id)

    def test_webhook_marks_paid(self) -> None:
        start_payment(self.order.pk)
        self.order.refresh_from_db()
        body = self.event()
        self.assertTrue(handle_event(body, sign(body)))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'paid')
        self.assertTrue(self.order.paid)

    def test_webhook_is_idempotent(self) -> None:
        start_payment(self.order.pk)
        self.order.refresh_from_db()
        body = self.event()
        self.assertTrue(handle_event(body, sign(body)))
        self.assertFalse(handle_event(body, sign(body)))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'paid')

    def test_bad_signature_rejected(self) -> None:
        start_payment(self.order.pk)
        self.order.refresh_from_db()
        with self.assertRaises(InvalidSignatureError):
            handle_event(self.event(), 'bad')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'pending')

    def test_wrong_amount_not_paid(self) -> None:
        start_payment(self.order.pk)
        self.order.refresh_from_db()
        body = self.event(amount='1.00')
        handle_event(body, sign(body))
        self.order.refresh_from_db()
        self.assertFalse(self.order.paid)
        self.assertEqual(self.order.status, 'created')

    def test_failed_payment_allows_retry(self) -> None:
        start_payment(self.order.pk)
        self.order.refresh_from_db()
        body = self.event('failed')
        handle_event(body, sign(body))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'created')
        start_payment(self.order.pk)

    def test_paid_order_cannot_be_paid_again(self) -> None:
        Order.objects.filter(pk=self.order.pk).update(status='paid')
        with self.assertRaises(PaymentNotAllowedError):
            start_payment(self.order.pk)

    def test_full_flow_with_redirects(self) -> None:
        response = self.client.post(reverse('orders:order_pay', args=[self.order.pk]))
        self.order.refresh_from_db()
        self.assertRedirects(response, reverse('orders:gateway', args=[self.order.payment_id]))
        response = self.client.post(reverse('orders:gateway', args=[self.order.payment_id]), {'pay': ''})
        self.assertRedirects(response, reverse('orders:order_detail', args=[self.order.pk]))
        self.order.refresh_from_db()
        self.assertTrue(self.order.paid)

    def test_webhook_endpoint(self) -> None:
        start_payment(self.order.pk)
        self.order.refresh_from_db()
        body = self.event()
        url = reverse('orders:webhook')
        bad = self.client.post(url, body, content_type='application/json', headers={'X-Signature': 'x'})
        self.assertEqual(bad.status_code, 400)
        good = self.client.post(url, body, content_type='application/json', headers={'X-Signature': sign(body)})
        self.assertEqual(good.status_code, 200)
        self.order.refresh_from_db()
        self.assertTrue(self.order.paid)
