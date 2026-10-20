from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from cart.cart import Cart

from .forms import OrderCreateForm
from .models import Order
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
