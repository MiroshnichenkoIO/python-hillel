from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from cart.cart import Cart

from .forms import OrderCreateForm
from .models import Order
from .services import EmptyCartError, OutOfStockError, create_order


def checkout(request: HttpRequest) -> HttpResponse:
    """Checkout"""
    error = ''
    form = OrderCreateForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            order = create_order(Cart(request), form.cleaned_data, request.user)
        except EmptyCartError:
            error = 'Кошик порожній'
        except OutOfStockError as exc:
            error = f'Недостатньо на складі: {exc}'
        else:
            return redirect('order_detail', pk=order.pk)
    return render(request, 'orders/checkout.html', {'form': form, 'error': error})


def order_detail(request: HttpRequest, pk: int) -> HttpResponse:
    """Order page"""
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), pk=pk)
    return render(request, 'orders/order_detail.html', {'order': order})
