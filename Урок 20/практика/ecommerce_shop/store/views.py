from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .cart import Cart
from .models import Order, Product
from .services import EmptyCartError, OutOfStockError, create_order


def product_list(request: HttpRequest) -> HttpResponse:
    """Catalog"""
    products = Product.objects.filter(is_active=True).select_related('category')
    return render(request, 'store/product_list.html', {'products': products, 'cart': Cart(request.session)})


@require_POST
def cart_add(request: HttpRequest, pk: int) -> HttpResponse:
    """Add to cart"""
    product = get_object_or_404(Product, pk=pk, is_active=True)
    Cart(request.session).add(product, int(request.POST.get('quantity', 1)))
    return redirect('cart_detail')


@require_POST
def cart_remove(request: HttpRequest, pk: int) -> HttpResponse:
    """Remove from cart"""
    Cart(request.session).remove(get_object_or_404(Product, pk=pk))
    return redirect('cart_detail')


def cart_detail(request: HttpRequest) -> HttpResponse:
    """Cart page"""
    return render(request, 'store/cart.html', {'cart': Cart(request.session)})


def checkout(request: HttpRequest) -> HttpResponse:
    """Checkout"""
    cart = Cart(request.session)
    error = ''
    if request.method == 'POST':
        try:
            order = create_order(cart, request.POST['customer_name'], request.POST['email'])
        except EmptyCartError:
            error = 'Кошик порожній'
        except OutOfStockError as exc:
            error = f'Недостатньо на складі: {exc}'
        else:
            return redirect('order_detail', pk=order.pk)
    return render(request, 'store/checkout.html', {'cart': cart, 'error': error})


def order_detail(request: HttpRequest, pk: int) -> HttpResponse:
    """Order page"""
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), pk=pk)
    return render(request, 'store/order_detail.html', {'order': order})
