import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import patch

import stripe
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from sales.models import Sale
from shop.models import Category, Product
from shop.services import set_stock
from shop.tests.factories import ProductFactory, get_stock

from .models import Order, OrderItem
from .services import pay_order

ORDER_DATA = {
    "first_name": "Ігор",
    "last_name": "Мірошниченко",
    "email": "igor@test.ua",
    "city": "Київ",
    "address": "вул. Хрещатик, 1",
    "payment": "card",
}


class CartTests(TestCase):
    """Кошик."""

    def setUp(self) -> None:
        """Дані."""
        category = Category.objects.create(name="Детектив", slug="detektiv")
        self.product = ProductFactory(
            name="Смерть на Нілі",
            brand="Агата Крісті",
            price=450,
            stock=5,
            category=category,
        )

    def add(self, quantity: int) -> None:
        """Додати."""
        self.client.post(
            reverse("cart:cart_add", args=[self.product.id]),
            {"quantity": quantity},
        )

    def test_add(self) -> None:
        """Додавання."""
        self.add(2)
        self.add(1)
        cart = self.client.session["cart"]
        self.assertEqual(cart[str(self.product.id)]["quantity"], 3)

    def test_add_more_than_stock(self) -> None:
        """Не більше залишку."""
        self.add(10)
        cart = self.client.session["cart"]
        self.assertEqual(cart[str(self.product.id)]["quantity"], 5)

    def test_remove(self) -> None:
        """Видалення."""
        self.add(2)
        self.client.post(reverse("cart:cart_remove", args=[self.product.id]))
        self.assertEqual(self.client.session["cart"], {})

    def test_clear(self) -> None:
        """Очищення."""
        self.add(2)
        self.client.post(reverse("cart:cart_clear"))
        self.assertNotIn("cart", self.client.session)


@override_settings(
    STRIPE_SECRET_KEY="test", STRIPE_WEBHOOK_SECRET="whsec_test"
)
class OrderTests(TestCase):
    """Замовлення."""

    def setUp(self) -> None:
        """Дані."""
        category = Category.objects.create(name="Детектив", slug="detektiv")
        self.product1 = ProductFactory(
            name="Смерть на Нілі",
            brand="Агата Крісті",
            price=450,
            stock=5,
            category=category,
        )
        self.product2 = ProductFactory(
            name="Вбивство у Східному експресі",
            brand="Агата Крісті",
            price=500,
            stock=3,
            category=category,
        )
        for product, quantity in ((self.product1, 2), (self.product2, 1)):
            self.client.post(
                reverse("cart:cart_add", args=[product.id]),
                {"quantity": quantity},
            )

    def test_empty_cart(self) -> None:
        """Порожній кошик."""
        self.client.post(reverse("cart:cart_clear"))
        response = self.client.get(reverse("orders:order_create"))
        self.assertRedirects(response, reverse("cart:cart_detail"))

    def test_create_order(self) -> None:
        """Нове замовлення."""
        response = self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        self.assertRedirects(
            response, reverse("orders:payment_process", args=[order.id])
        )
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(order.get_total_cost(), 1400)
        self.assertFalse(self.client.session.get("cart"))
        self.assertEqual(get_stock(self.product1), 5)

    def test_order_user(self) -> None:
        """Замовлення користувача."""
        user = get_user_model().objects.create_user("buyer", "", "pass12345")
        self.client.force_login(user)
        self.client.post(
            reverse("cart:cart_add", args=[self.product1.id]), {"quantity": 1}
        )
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        self.assertEqual(Order.objects.get().user, user)

    def test_email(self) -> None:
        """Лист."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["igor@test.ua"])
        self.assertIn("1400", mail.outbox[0].body)

    def test_atomic_rollback(self) -> None:
        """Відкат."""
        set_stock(self.product2, 0)
        response = self.client.post(reverse("orders:order_create"), ORDER_DATA)
        self.assertRedirects(response, reverse("cart:cart_detail"))
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)
        self.assertEqual(get_stock(self.product1), 5)
        self.assertEqual(len(mail.outbox), 0)

    def test_no_stripe_key(self) -> None:
        """Без ключа Stripe."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        url = reverse("orders:payment_process", args=[Order.objects.get().id])
        with self.settings(STRIPE_SECRET_KEY=""):
            self.assertNotContains(self.client.get(url), "Stripe")
        with self.settings(STRIPE_SECRET_KEY="test"):
            self.assertContains(self.client.get(url), "Stripe")

    @patch("orders.views.stripe.checkout.Session.create")
    def test_stripe_error(self, create) -> None:
        """Збій Stripe."""
        create.side_effect = stripe.StripeError("secret details")
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        url = reverse("orders:payment_process", args=[Order.objects.get().id])
        response = self.client.post(url)
        self.assertContains(response, "Не вдалося перейти до оплати")
        self.assertNotContains(response, "secret details")

    @patch("orders.views.stripe.checkout.Session.create")
    def test_stripe_checkout(self, create) -> None:
        """Stripe Checkout."""
        create.return_value = SimpleNamespace(
            id="cs_test_1", url="https://checkout.stripe.com/c/pay/cs_test_1"
        )
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        response = self.client.post(
            reverse("orders:payment_process", args=[order.id])
        )
        self.assertRedirects(
            response, create.return_value.url, fetch_redirect_response=False
        )
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["mode"], "payment")
        price_data = kwargs["line_items"][0]["price_data"]
        self.assertEqual(price_data["unit_amount"], 45000)
        order.refresh_from_db()
        self.assertEqual(order.stripe_id, "cs_test_1")

    def send_event(self, **session) -> int:
        """Подія з підписом Stripe."""
        event = {
            "id": "evt_1",
            "object": "event",
            "type": "checkout.session.completed",
            "data": {"object": {"object": "checkout.session", **session}},
        }
        body = json.dumps(event)
        now = int(time.time())
        signature = hmac.new(
            b"whsec_test", f"{now}.{body}".encode(), hashlib.sha256
        ).hexdigest()
        response = self.client.post(
            reverse("orders:stripe_webhook"),
            body,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=f"t={now},v1={signature}",
        )
        return response.status_code

    def test_webhook_paid(self) -> None:
        """Вебхук."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        status = self.send_event(
            payment_status="paid", client_reference_id=str(order.id)
        )
        self.assertEqual(status, 200)
        order.refresh_from_db()
        self.assertTrue(order.paid)
        self.assertFalse(order.problem)
        self.assertEqual(order.sale.total, 1400)
        self.assertEqual(order.sale.channel, "online")
        self.assertEqual(get_stock(self.product1), 3)

    def test_paid_twice(self) -> None:
        """Подія двічі."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        pay_order(order.id)
        pay_order(order.id)
        self.assertEqual(Sale.objects.count(), 1)
        self.assertEqual(get_stock(self.product1), 3)

    def test_problem_order(self) -> None:
        """Товар встигли продати."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        set_stock(self.product2, 0)
        order = Order.objects.get()
        pay_order(order.id)
        order.refresh_from_db()
        self.assertTrue(order.paid)
        self.assertTrue(order.problem)
        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(get_stock(self.product1), 5)

    @patch("orders.views.stripe.checkout.Session.create")
    def test_no_stock_before_payment(self, create) -> None:
        """Не платимо за відсутнє."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        set_stock(self.product2, 0)
        url = reverse("orders:payment_process", args=[Order.objects.get().id])
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Недостатньо на складі")
        create.assert_not_called()

    def test_admin_mark_paid(self) -> None:
        """Оплата в адмінці."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        admin = get_user_model().objects.create_superuser("admin", "", "admin")
        self.client.force_login(admin)
        self.client.post(
            reverse("admin:orders_order_changelist"),
            {"action": "mark_paid", "_selected_action": [order.id]},
        )
        self.assertEqual(Sale.objects.get().order, order)

    def test_webhook_bad_signature(self) -> None:
        """Чужий підпис."""
        response = self.client.post(
            reverse("orders:stripe_webhook"),
            b"{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=bad",
        )
        self.assertEqual(response.status_code, 400)

    def test_admin_inline(self) -> None:
        """Адмінка."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        admin = get_user_model().objects.create_superuser("admin", "", "admin")
        self.client.force_login(admin)
        response = self.client.get(
            reverse("admin:orders_order_change", args=[order.id])
        )
        self.assertContains(response, "Смерть на Нілі")
        self.assertContains(response, "items-TOTAL_FORMS")

    def test_foreign_order_404(self) -> None:
        """Чуже замовлення."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        self.client.logout()
        response = self.client.get(
            reverse("orders:payment_process", args=[order.id])
        )
        self.assertEqual(response.status_code, 404)

    def test_owner_order(self) -> None:
        """Своє замовлення."""
        user = get_user_model().objects.create_user("buyer", "", "pass12345")
        order = Order.objects.create(user=user, **ORDER_DATA)
        self.client.force_login(user)
        response = self.client.get(
            reverse("orders:payment_canceled", args=[order.id])
        )
        self.assertEqual(response.status_code, 200)

    def test_paid_order_redirect(self) -> None:
        """Вже оплачено."""
        self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        Order.objects.filter(id=order.id).update(paid=True, status="paid")
        response = self.client.post(
            reverse("orders:payment_process", args=[order.id])
        )
        self.assertRedirects(
            response, reverse("orders:payment_completed", args=[order.id])
        )

    def test_deleted_product(self) -> None:
        """Товар видалено."""
        Product.objects.filter(id=self.product2.id).delete()
        response = self.client.post(reverse("orders:order_create"), ORDER_DATA)
        order = Order.objects.get()
        self.assertRedirects(
            response, reverse("orders:payment_process", args=[order.id])
        )
        self.assertEqual(order.items.count(), 1)

    def test_webhook_without_order(self) -> None:
        """Подія без замовлення."""
        self.assertEqual(self.send_event(payment_status="paid"), 200)
        self.assertFalse(Sale.objects.exists())
