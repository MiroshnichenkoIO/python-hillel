from decimal import Decimal
from smtplib import SMTPException
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.sessions.backends.base import SessionBase
from django.test import SimpleTestCase

from cart.cart import Cart
from catalog.models import Product

from .forms import OrderCreateForm
from .models import Order, OrderItem
from .utils import send_order_confirmation_email


CUSTOMER = {
    'first_name': 'Ihor', 'last_name': 'M', 'email': 'i@x.com',
    'phone': '+380501234567', 'address': 'Shevchenka 1', 'city': 'Kyiv',
}


class OrderItemUnitTests(SimpleTestCase):
    """OrderItem without DB"""

    def test_get_cost(self) -> None:
        item = OrderItem(price=Decimal('199.99'), quantity=3)
        self.assertEqual(item.get_cost(), Decimal('599.97'))

    def test_db_is_forbidden(self) -> None:
        with self.assertRaises(AssertionError):
            Order.objects.count()


class OrderCreateFormUnitTests(SimpleTestCase):
    """Checkout form"""

    def test_valid(self) -> None:
        self.assertTrue(OrderCreateForm(data=CUSTOMER).is_valid())

    def test_bad_email(self) -> None:
        form = OrderCreateForm(data={**CUSTOMER, 'email': 'not-email'})
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_city_required(self) -> None:
        form = OrderCreateForm(data={**CUSTOMER, 'city': ''})
        self.assertFalse(form.is_valid())
        self.assertEqual(list(form.errors), ['city'])


class CartUnitTests(SimpleTestCase):
    """Cart in fake session"""

    def setUp(self) -> None:
        self.cart = Cart(SimpleNamespace(session=SessionBase()))
        self.phone = Product(id=1, price=Decimal('100.00'), stock=5)

    def test_add_and_total(self) -> None:
        self.cart.add(self.phone, quantity=2)
        self.assertEqual(len(self.cart), 2)
        self.assertEqual(self.cart.get_total_price(), Decimal('200.00'))

    def test_limited_by_stock(self) -> None:
        self.cart.add(self.phone, quantity=20)
        self.assertEqual(len(self.cart), 5)


class EmailUnitTests(SimpleTestCase):
    """Email with fake order"""

    def setUp(self) -> None:
        self.order = Mock(
            id=7, first_name='Ihor', last_name='M', email='i@x.com',
            city='Kyiv', address='Shevchenka 1',
        )
        self.order.get_global_cost.return_value = Decimal('399.98')

    @patch('orders.utils.send_mail')
    def test_text_and_recipient(self, send_mail: Mock) -> None:
        self.assertTrue(send_order_confirmation_email(self.order))
        kwargs = send_mail.call_args.kwargs
        self.assertEqual(kwargs['recipient_list'], ['i@x.com'])
        self.assertIn('399.98 грн', kwargs['message'])

    @patch('orders.utils.send_mail', side_effect=SMTPException('down'))
    def test_smtp_error_returns_false(self, send_mail: Mock) -> None:
        self.assertFalse(send_order_confirmation_email(self.order))
