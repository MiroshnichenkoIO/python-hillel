from decimal import Decimal

import io
import tempfile
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from cart.cart import Cart
from catalog.models import Category, Product

from PIL import Image

from .models import Customer, Order, OrderItem
from .services import EmptyCartError, OutOfStockError, create_order


CUSTOMER = {
    'first_name': 'Ihor', 'last_name': 'M', 'email': 'i@x.com',
    'phone': '+380501234567', 'address': 'Shevchenka 1', 'city': 'Kyiv',
}


class ShopTests(TestCase):
    def setUp(self) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        self.phone = Product.objects.create(
            category=category, name='Phone', slug='phone', sku='P-1', price=Decimal('199.99'), stock=5,
        )

    def request(self) -> SimpleNamespace:
        return SimpleNamespace(session=self.client.session)

    def test_cart_add_and_total(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 2})
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 1})
        cart = Cart(self.request())
        self.assertEqual(len(cart), 3)
        self.assertEqual(cart.get_total_price(), Decimal('599.97'))

    def test_cart_override_quantity(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 3})
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 1, 'override': 'True'})
        self.assertEqual(len(Cart(self.request())), 1)

    def test_cart_invalid_form_ignored(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 99})
        self.assertEqual(len(Cart(self.request())), 0)

    def test_cart_remove(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 2})
        self.client.post(reverse('cart:cart_remove', args=[self.phone.pk]))
        self.assertEqual(len(Cart(self.request())), 0)

    def test_cart_limited_by_stock(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 20})
        self.assertEqual(len(Cart(self.request())), 5)

    def test_checkout_snapshot_and_stock(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 2})
        self.client.post(reverse('orders:order_create'), CUSTOMER)
        order = Order.objects.get()
        self.phone.refresh_from_db()
        self.assertEqual(self.phone.stock, 3)
        self.phone.price = Decimal('1.00')
        self.phone.save()
        self.assertEqual(order.get_global_cost(), Decimal('399.98'))
        self.assertEqual((order.first_name, order.city), ('Ihor', 'Kyiv'))
        self.assertIsNone(order.customer)
        self.assertEqual(Customer.objects.count(), 0)
        self.assertEqual(len(Cart(self.request())), 0)

    def test_empty_cart(self) -> None:
        self.client.get(reverse('cart:cart_detail'))
        with self.assertRaises(EmptyCartError):
            create_order(Cart(self.request()), CUSTOMER)

    def test_rollback_on_out_of_stock(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 3})
        Product.objects.filter(pk=self.phone.pk).update(stock=1)
        with self.assertRaises(OutOfStockError):
            create_order(Cart(self.request()), CUSTOMER)
        self.assertEqual(Order.objects.count(), 0)

    def test_category_url(self) -> None:
        response = self.client.get(self.phone.category.get_absolute_url())
        self.assertContains(response, 'Phone')

    def test_product_detail(self) -> None:
        response = self.client.get(self.phone.get_absolute_url())
        self.assertContains(response, 'P-1')
        self.assertEqual(str(self.phone), 'Phone (P-1)')

    def test_checkout_logged_in_user_reuses_profile(self) -> None:
        user = get_user_model().objects.create_user('ihor', password='x')
        self.client.force_login(user)
        for _ in range(2):
            self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 1})
            self.client.post(reverse('orders:order_create'), CUSTOMER)
        self.assertEqual(Customer.objects.filter(user=user).count(), 1)
        self.assertEqual(Order.objects.count(), 2)
        self.assertEqual({o.customer.user for o in Order.objects.all()}, {user})

    def test_order_keeps_contacts_after_customer_deleted(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 1})
        self.client.force_login(get_user_model().objects.create_user('ihor', password='x'))
        self.client.post(reverse('orders:order_create'), CUSTOMER)
        self.assertIsNotNone(Order.objects.get().customer)
        Customer.objects.get().delete()
        order = Order.objects.get()
        self.assertIsNone(order.customer)
        self.assertEqual((order.last_name, order.phone), ('M', '+380501234567'))

    def test_order_item_str(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 2})
        self.client.post(reverse('orders:order_create'), CUSTOMER)
        item = Order.objects.get().items.get()
        self.assertEqual(str(item), f'Товар №{self.phone.pk} у замовленні №{item.order_id}')
        self.assertEqual(item.get_cost(), Decimal('399.98'))

    def test_checkout_form_prefilled_from_profile(self) -> None:
        user = get_user_model().objects.create_user('ihor', password='x')
        Customer.objects.filter(user=user).update(**CUSTOMER)
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 1})
        self.assertNotContains(self.client.get(reverse('orders:order_create')), 'Shevchenka')
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse('orders:order_create')), 'Shevchenka 1')

    def test_signal_decreases_stock_once(self) -> None:
        order = Order.objects.create(customer=None, **CUSTOMER)
        item = OrderItem.objects.create(order=order, product=self.phone, price=self.phone.price, quantity=2)
        self.phone.refresh_from_db()
        self.assertEqual(self.phone.stock, 3)
        item.quantity = 1
        item.save()
        self.phone.refresh_from_db()
        self.assertEqual(self.phone.stock, 3)

    def test_signal_creates_empty_profile_for_new_user(self) -> None:
        user = get_user_model().objects.create_user('new', password='x')
        self.assertEqual(Customer.objects.filter(user=user).count(), 1)
        self.assertEqual(user.customer_profile.first_name, '')
        user.save()
        self.assertEqual(Customer.objects.filter(user=user).count(), 1)

    def test_checkout_invalid_form(self) -> None:
        self.client.post(reverse('cart:cart_add', args=[self.phone.pk]), {'quantity': 1})
        response = self.client.post(reverse('orders:order_create'), {**CUSTOMER, 'email': 'bad'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    def test_customer_profile(self) -> None:
        user = get_user_model().objects.create_user('ihor', password='x')
        customer = user.customer_profile
        Customer.objects.filter(pk=customer.pk).update(**CUSTOMER)
        customer.refresh_from_db()
        self.assertEqual(user.customer_profile, customer)
        self.assertEqual(str(customer), 'Ihor M (i@x.com)')

    def test_product_image_upload(self) -> None:
        buffer = io.BytesIO()
        Image.new('RGB', (4, 4), 'red').save(buffer, 'PNG')
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            self.phone.image = SimpleUploadedFile('phone.png', buffer.getvalue(), content_type='image/png')
            self.phone.save()
            self.assertRegex(self.phone.image.name, r'^products/\d{4}/\d{2}/\d{2}/phone.*\.png$')
            self.assertContains(self.client.get(self.phone.get_absolute_url()), self.phone.image.url)
