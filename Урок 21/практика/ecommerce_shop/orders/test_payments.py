from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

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
        url = reverse('orders:fakepay_webhook')
        bad = self.client.post(url, body, content_type='application/json', headers={'X-Signature': 'x'})
        self.assertEqual(bad.status_code, 400)
        good = self.client.post(url, body, content_type='application/json', headers={'X-Signature': sign(body)})
        self.assertEqual(good.status_code, 200)
        self.order.refresh_from_db()
        self.assertTrue(self.order.paid)


class StripeCheckoutTests(TestCase):
    setUp = PaymentTests.setUp
    def test_process_page_and_session(self) -> None:
        url = reverse('orders:payment_process', args=[self.order.pk])
        response = self.client.get(url)
        self.assertTemplateUsed(response, 'orders/process.html')
        self.assertContains(response, 'Сплатити через Stripe')
        self.assertContains(response, reverse('orders:payment_canceled', args=[self.order.pk]))
        session = SimpleNamespace(id='cs_test_1', url='https://checkout.stripe.com/pay/cs_test_1')
        with patch('orders.views.stripe.checkout.Session.create', return_value=session) as create:
            response = self.client.post(url)
        self.assertRedirects(response, session.url, fetch_redirect_response=False)
        self.order.refresh_from_db()
        self.assertEqual(self.order.stripe_id, 'cs_test_1')
        data = create.call_args.kwargs
        self.assertEqual(data['client_reference_id'], self.order.pk)
        self.assertEqual(data['line_items'][0]['price_data']['unit_amount'], 10000)
        self.assertEqual(data['line_items'][0]['quantity'], 2)

    def test_stripe_error_shown(self) -> None:
        url = reverse('orders:payment_process', args=[self.order.pk])
        with patch('orders.views.stripe.checkout.Session.create', side_effect=Exception('boom')):
            response = self.client.post(url)
        self.assertContains(response, 'boom')


class AttrDict(dict):
    __getattr__ = dict.__getitem__


class StripeWebhookTests(TestCase):
    setUp = PaymentTests.setUp

    def event(self, **session: object) -> dict:
        data = {'mode': 'payment', 'payment_status': 'paid', 'client_reference_id': str(self.order.pk)}
        return {'type': 'checkout.session.completed', 'data': {'object': AttrDict({**data, **session})}}

    def post(self, event: dict):
        with patch('orders.views.stripe.Webhook.construct_event', return_value=event):
            return self.client.post(
                reverse('orders:stripe_webhook'), b'{}', content_type='application/json',
                headers={'Stripe-Signature': 't=1,v1=x'},
            )

    def test_completed_marks_paid_once(self) -> None:
        self.assertEqual(self.post(self.event()).status_code, 200)
        self.order.refresh_from_db()
        self.assertTrue(self.order.paid)
        self.assertEqual(self.order.status, 'paid')
        self.assertEqual(self.post(self.event()).status_code, 200)

    def test_unknown_order_404(self) -> None:
        self.assertEqual(self.post(self.event(client_reference_id='99999')).status_code, 404)

    def test_response_is_json(self) -> None:
        self.assertEqual(self.post(self.event()).json(), {'status': 'success'})

    def test_unpaid_session_ignored(self) -> None:
        self.post(self.event(payment_status='unpaid'))
        self.order.refresh_from_db()
        self.assertFalse(self.order.paid)

    def test_other_event_ignored(self) -> None:
        self.post({'type': 'charge.refunded', 'data': {'object': {}}})
        self.order.refresh_from_db()
        self.assertFalse(self.order.paid)

    def test_bad_signature_400(self) -> None:
        response = self.client.post(
            reverse('orders:stripe_webhook'), b'{}', content_type='application/json',
            headers={'Stripe-Signature': 't=1,v1=bad'},
        )
        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.assertFalse(self.order.paid)

    def test_broken_body_400(self) -> None:
        with patch('orders.views.stripe.Webhook.construct_event', side_effect=ValueError):
            response = self.client.post(reverse('orders:stripe_webhook'), b'x', content_type='application/json')
        self.assertEqual(response.status_code, 400)


class ResultPagesTests(TestCase):
    setUp = PaymentTests.setUp

    def test_canceled_page_links_back_to_payment(self) -> None:
        response = self.client.get(reverse('orders:payment_canceled', args=[self.order.pk]))
        self.assertTemplateUsed(response, 'orders/canceled.html')
        self.assertContains(response, f'Ви скасували платіж для замовлення №{self.order.pk}')
        self.assertContains(response, reverse('orders:payment_process', args=[self.order.pk]))

    def test_completed_page(self) -> None:
        response = self.client.get(reverse('orders:payment_completed', args=[self.order.pk]))
        self.assertTemplateUsed(response, 'orders/completed.html')
