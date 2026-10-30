import stripe
from django.conf import settings
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from cart.cart import Cart

from .forms import OrderCreateForm
from .models import Customer, Order, OrderItem
from .payments import (
    InvalidSignatureError, PaymentNotAllowedError, build_event, handle_event, sign, start_payment,
)
from .utils import send_order_confirmation_email


stripe.api_key = settings.STRIPE_SECRET_KEY


@transaction.atomic
def order_create(request: HttpRequest) -> HttpResponse:
    """Checkout"""
    cart = Cart(request)
    if len(cart) == 0:
        return redirect('cart:cart_detail')
    if request.method == 'POST':
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            if request.user.is_authenticated:
                customer, _ = Customer.objects.get_or_create(
                    user=request.user,
                    defaults={
                        'first_name': order.first_name,
                        'last_name': order.last_name,
                        'email': order.email,
                        'phone': order.phone,
                        'address': order.address,
                        'city': order.city,
                    },
                )
                order.customer = customer
            order.save()
            for item in cart:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    price=item['price'],
                    quantity=item['quantity'],
                )
            cart.clear()
            return redirect('orders:payment_process', order_id=order.id)
    else:
        initial_data = {}
        if request.user.is_authenticated and hasattr(request.user, 'customer_profile'):
            c = request.user.customer_profile
            initial_data = {
                'first_name': c.first_name,
                'last_name': c.last_name,
                'email': c.email,
                'phone': c.phone,
                'address': c.address,
                'city': c.city,
            }
        form = OrderCreateForm(initial=initial_data)
    return render(request, 'orders/created.html', {'cart': cart, 'form': form})


def payment_process(request: HttpRequest, order_id: int) -> HttpResponse:
    """Create session for paid in Stripe Checkout"""
    order = get_object_or_404(Order, id=order_id)
    if request.method == 'POST':
        success_url = request.build_absolute_uri(reverse('orders:payment_completed', args=[order.id]))
        cancel_url = request.build_absolute_uri(reverse('orders:payment_canceled', args=[order.id]))
        session_data = {
            'mode': 'payment',
            'client_reference_id': order.id,
            'success_url': success_url,
            'cancel_url': cancel_url,
            'line_items': [],
        }
        for item in order.items.all():
            session_data['line_items'].append({
                'price_data': {
                    'unit_amount': int(item.price * 100),
                    'currency': 'uah',
                    'product_data': {
                        'name': item.product.name,
                    },
                },
                'quantity': item.quantity,
            })
        try:
            session = stripe.checkout.Session.create(**session_data)
            order.stripe_id = session.id
            order.save(update_fields=['stripe_id'])
            return redirect(session.url, code=303)
        except Exception as ex:
            return render(request, 'orders/payment_error.html', {'error': str(ex)})
    return render(request, 'orders/process.html', {'order': order})


def payment_completed(request: HttpRequest, order_id: int) -> HttpResponse:
    """Page for success_url"""
    order = get_object_or_404(Order, id=order_id)
    return render(request, 'orders/completed.html', {'order': order})


def payment_canceled(request: HttpRequest, order_id: int) -> HttpResponse:
    """Page for cancel_url"""
    order = get_object_or_404(Order, id=order_id)
    return render(request, 'orders/canceled.html', {'order': order})


def order_detail(request: HttpRequest, pk: int) -> HttpResponse:
    """Order page"""
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), pk=pk)
    return render(request, 'orders/order_detail.html', {'order': order})


def order_pay(request: HttpRequest, pk: int) -> HttpResponse:
    """Start payment and redirect to the gateway"""
    if request.method != 'POST':
        return redirect('orders:order_detail', pk=pk)
    get_object_or_404(Order, pk=pk)
    try:
        payment_id = start_payment(pk)
    except PaymentNotAllowedError:
        return redirect('orders:order_detail', pk=pk)
    return redirect('orders:gateway', payment_id=payment_id)


def gateway(request: HttpRequest, payment_id: str) -> HttpResponse:
    """Fake payment page of the provider"""
    order = get_object_or_404(Order, payment_id=payment_id)
    if request.method == 'POST':
        result = 'success' if 'pay' in request.POST else 'failed'
        body = build_event(payment_id, result, order.get_global_cost())
        handle_event(body, sign(body))
        return redirect('orders:order_detail', pk=order.pk)
    return render(request, 'orders/gateway.html', {'order': order})


@csrf_exempt
def payment_webhook(request: HttpRequest) -> HttpResponse:
    """Safety handler for webhook"""
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    event = None
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET,
        )
    except ValueError:
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        return HttpResponse(status=400)
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        if session.mode == 'payment' and session.payment_status == 'paid':
            order_id = session.get('client_reference_id')
            if order_id:
                try:
                    order = Order.objects.get(id=order_id)
                    order.paid = True
                    order.status = 'paid'
                    order.save(update_fields=['paid', 'status'])
                    send_order_confirmation_email(order)
                except Order.DoesNotExist:
                    return HttpResponse(status=404)
    return JsonResponse({'status': 'success'})


@csrf_exempt
@require_POST
def fakepay_webhook(request: HttpRequest) -> HttpResponse:
    """Webhook of FakePay"""
    try:
        handle_event(request.body, request.headers.get('X-Signature', ''))
    except InvalidSignatureError:
        return HttpResponse(status=400)
    except Order.DoesNotExist:
        return HttpResponse(status=404)
    return HttpResponse(status=200)
