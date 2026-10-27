from unittest.mock import patch

from django.core import mail
from django.test import TestCase

from .models import Order
from .utils import send_order_confirmation_email


class SendOrderConfirmationEmailTests(TestCase):
    """Email tests"""

    def setUp(self) -> None:
        self.order = Order.objects.create(
            first_name='Ivan', last_name='Petrenko', email='ivan@example.com',
            phone='0501234567', address='Shevchenka 1', city='Kyiv',
        )

    def test_teacher_code_fails_on_get_total_cost(self) -> None:
        with self.assertRaises(AttributeError):
            send_order_confirmation_email(self.order)
        self.assertEqual(len(mail.outbox), 0)

    def test_email_sent_when_get_total_cost_exists(self) -> None:
        with patch.object(Order, 'get_total_cost', Order.get_global_cost, create=True):
            self.assertTrue(send_order_confirmation_email(self.order))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, f'Замовлення №{self.order.id} успішно оформлено')
        self.assertEqual(mail.outbox[0].to, ['ivan@example.com'])
        self.assertIn('Загальна вартість: 0 грн.', mail.outbox[0].body)
