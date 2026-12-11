import logging

import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import QuerySet
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from cart.cart import Cart
from sales.services import SaleError
from shop.services import OutOfStockError

from .forms import OrderCreateForm
from .models import Order
from .services import (
    add_items,
    cancel_order,
    check_lines,
    get_lines,
    pay_order,
)
from .tasks import send_order_email_task

stripe.api_key = settings.STRIPE_SECRET_KEY

logger = logging.getLogger("orders")

PAID_EVENTS = (
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
)


class OrderListView(LoginRequiredMixin, ListView):
    """Мої замовлення."""

    template_name = "orders/list.html"
    paginate_by = 20

    def get_queryset(self) -> QuerySet[Order]:
        """Лише свої."""
        orders = Order.objects.filter(user=self.request.user)
        return orders.select_related("pickup").prefetch_related("items")


def get_user_order(request: HttpRequest, order_id: int) -> Order:
    """Повертає замовлення, тільки якщо воно належить поточному покупцю."""
    order = get_object_or_404(Order, id=order_id)
    is_owner = request.user.is_authenticated and order.user == request.user
    if not is_owner and request.session.get("order_id") != order.id:
        raise Http404
    return order


@transaction.atomic
def save_order(
    request: HttpRequest, form: OrderCreateForm, lines: list[dict]
) -> Order:
    """Зберігає замовлення з рядками."""
    order = form.save(commit=False)
    if request.user.is_authenticated:
        order.user = request.user
    order.save()
    add_items(order, lines)
    return order


def order_create(request: HttpRequest) -> HttpResponse:
    """Оформлює замовлення з кошика, якщо товар є на складі."""
    cart = Cart(request)
    lines = [
        {key: item[key] for key in ("product", "price", "quantity")}
        for item in cart
    ]
    if not lines:
        return redirect("cart:cart_detail")

    if request.method == "POST":
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            try:
                order = save_order(request, form, lines)
            except OutOfStockError as error:
                message = _("Недостатньо на складі: %(name)s") % {
                    "name": error
                }
                if form.cleaned_data["pickup"]:
                    form.add_error("pickup", message)
                else:
                    messages.error(request, message)
                    return redirect("cart:cart_detail")
            else:
                cart.clear()
                request.session["order_id"] = order.id
                send_order_email_task.delay(order.id)
                return redirect("orders:payment_process", order_id=order.id)
    else:
        form = OrderCreateForm()

    return render(request, "orders/create.html", {"cart": cart, "form": form})


def payment_process(request: HttpRequest, order_id: int) -> HttpResponse:
    """Показує сторінку оплати, а на POST створює сесію Stripe Checkout."""
    order = get_user_order(request, order_id)
    if order.paid:
        return redirect("orders:payment_completed", order_id=order.id)

    items = order.items.select_related("product")
    can_pay = (
        bool(settings.STRIPE_SECRET_KEY)
        and order.status == Order.Status.NEW
        and order.payment == Order.Payment.CARD
    )
    if request.method == "POST" and can_pay:
        try:
            check_lines(order, get_lines(order))
        except OutOfStockError as error:
            messages.error(
                request,
                _("Недостатньо на складі: %(name)s") % {"name": error},
            )
            return redirect("orders:payment_process", order_id=order.id)
        success_url = request.build_absolute_uri(
            reverse("orders:payment_completed", args=[order.id])
        )
        cancel_url = request.build_absolute_uri(
            reverse("orders:payment_canceled", args=[order.id])
        )
        session_data = {
            "mode": "payment",
            "client_reference_id": str(order.id),
            "success_url": success_url,
            "cancel_url": cancel_url,
            "line_items": [],
        }
        for item in items:
            session_data["line_items"].append(
                {
                    "price_data": {
                        "unit_amount": int(item.price * 100),
                        "currency": "uah",
                        "product_data": {"name": item.product.name},
                    },
                    "quantity": item.quantity,
                }
            )
        try:
            session = stripe.checkout.Session.create(**session_data)
        except stripe.StripeError as error:
            logger.error("Stripe, замовлення %s: %s", order.id, error)
            return render(
                request, "orders/payment_error.html", {"order": order}
            )
        order.stripe_id = session.id
        order.save(update_fields=["stripe_id"])
        return redirect(session.url)

    context = {
        "order": order,
        "items": items,
        "can_pay": can_pay,
    }
    return render(request, "orders/process.html", context)


def payment_completed(request: HttpRequest, order_id: int) -> HttpResponse:
    """Сторінка, куди Stripe повертає покупця після успішної оплати."""
    order = get_user_order(request, order_id)
    return render(request, "orders/completed.html", {"order": order})


def payment_canceled(request: HttpRequest, order_id: int) -> HttpResponse:
    """Сторінка, куди Stripe повертає покупця, якщо оплату скасовано."""
    order = get_user_order(request, order_id)
    return render(request, "orders/canceled.html", {"order": order})


@require_POST
def order_cancel(request: HttpRequest, order_id: int) -> HttpResponse:
    """Покупець скасовує ще не оплачене замовлення."""
    order = get_user_order(request, order_id)
    if order.paid:
        messages.error(
            request, _("Оплачене замовлення скасовує лише менеджер")
        )
    else:
        try:
            cancel_order(order)
            messages.success(request, _("Замовлення скасовано"))
        except SaleError as error:
            messages.error(request, str(error))
    return redirect("orders:payment_process", order_id=order.id)


@csrf_exempt
@require_POST
def stripe_webhook(request: HttpRequest) -> HttpResponse:
    """Приймає подію від Stripe, перевіряє підпис і проводить оплату."""
    try:
        event = stripe.Webhook.construct_event(
            request.body,
            request.META.get("HTTP_STRIPE_SIGNATURE"),
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse(status=400)

    if event["type"] in PAID_EVENTS:
        session = event.to_dict()["data"]["object"]
        order_id = session.get("client_reference_id")
        if order_id and session.get("payment_status") == "paid":
            pay_order(order_id)

    return HttpResponse(status=200)


async def my_orders_api(request: HttpRequest) -> JsonResponse:
    """Асинхронно повертає JSON зі списком замовлень поточного користувача."""
    user = await request.auser()
    if not user.is_authenticated:
        return JsonResponse({"error": _("Потрібно увійти")}, status=401)
    orders = [
        {
            "id": order.id,
            "title": str(order),
            "paid": order.paid,
            "status": order.status,
            "created_at": order.created_at,
        }
        async for order in Order.objects.filter(user=user)
    ]
    return JsonResponse({"count": len(orders), "orders": orders})
