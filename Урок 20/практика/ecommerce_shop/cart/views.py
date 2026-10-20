from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import Product

from .cart import Cart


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
    return render(request, 'cart/cart.html')
