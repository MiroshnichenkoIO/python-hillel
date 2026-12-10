from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from shop.models import Product

from .cart import Cart
from .forms import CartAddProductForm


@require_POST
def cart_add(request: HttpRequest, product_id: int) -> HttpResponse:
    """Додає товар в кошик або змінює його кількість."""
    cart = Cart(request)
    product = get_object_or_404(Product.objects.online(), id=product_id)
    form = CartAddProductForm(request.POST)
    if form.is_valid():
        cd = form.cleaned_data
        cart.add(
            product=product,
            quantity=cd["quantity"],
            override_quantity=cd["override"],
        )
    return redirect("cart:cart_detail")


@require_POST
def cart_remove(request: HttpRequest, product_id: int) -> HttpResponse:
    """Прибирає товар з кошика."""
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product)
    return redirect("cart:cart_detail")


@require_POST
def cart_clear(request: HttpRequest) -> HttpResponse:
    """Видаляє з кошика всі товари."""
    cart = Cart(request)
    cart.clear()
    return redirect("cart:cart_detail")


def cart_detail(request: HttpRequest) -> HttpResponse:
    """Показує вміст кошика і загальну суму."""
    cart = Cart(request)
    return render(request, "cart/detail.html", {"cart": cart})
