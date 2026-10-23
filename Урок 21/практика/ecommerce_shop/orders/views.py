from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from cart.cart import Cart

from .forms import OrderCreateForm
from .models import Order
from .payments import (
    InvalidSignatureError, PaymentNotAllowedError, build_event, handle_event, sign, start_payment,
)
from .services import EmptyCartError, OutOfStockError, create_order


def order_create(request: HttpRequest) -> HttpResponse:
    """Checkout"""
    error = ''
    initial_data = {}
    if request.user.is_authenticated and hasattr(request.user, 'customer_profile'):
        c = request.user.customer_profile
        initial_data = {
            'first_name': c.first_name, 'last_name': c.last_name, 'email': c.email,
            'phone': c.phone, 'address': c.address, 'city': c.city,
        }
    form = OrderCreateForm(request.POST or None, initial=initial_data)
    if request.method == 'POST' and form.is_valid():
        try:
            order = create_order(Cart(request), form.cleaned_data, request.user)
        except EmptyCartError:
            error = 'Кошик порожній'
        except OutOfStockError as exc:
            error = f'Недостатньо на складі: {exc}'
        else:
            return redirect('orders:order_detail', pk=order.pk)
    return render(request, 'orders/create.html', {'form': form, 'error': error})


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
@require_POST
def payment_webhook(request: HttpRequest) -> HttpResponse:
    """Webhook from the provider"""
    try:
        handle_event(request.body, request.headers.get('X-Signature', ''))
    except InvalidSignatureError:
        return HttpResponse(status=400)
    except Order.DoesNotExist:
        return HttpResponse(status=404)
    return HttpResponse(status=200)
