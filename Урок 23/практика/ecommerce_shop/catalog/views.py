import httpx
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render

from cart.forms import CartAddProductForm

from .models import Category, Product


def product_list(request: HttpRequest, category_slug: str | None = None) -> HttpResponse:
    """Catalog"""
    products = Product.objects.filter(is_active=True).select_related('category')
    category = None
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category__in=[category, *category.children.all()])
    context = {
        'products': products, 'category': category, 'categories': Category.objects.filter(parent=None),
        'cart_product_form': CartAddProductForm(),
    }
    return render(request, 'catalog/product_list.html', context)


def product_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """Product page"""
    product = Product.objects.filter(slug=slug, is_active=True).select_related('category').first()
    if product is None:
        raise Http404
    return render(request, 'catalog/product_detail.html', {'product': product, 'cart_product_form': CartAddProductForm()})


async def external_api_view(request):
    async with httpx.AsyncClient() as client:
        response = await client.get("https://jsonplaceholder.typicode.com/todos/1")
        data = response.json()
    return JsonResponse({"status": "success", "data": data})
