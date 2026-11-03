import httpx
from celery import shared_task
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django_redis import get_redis_connection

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


@shared_task
def handle_realtime_stock_event(product_id, new_stock):
    redis_conn = get_redis_connection('default')
    redis_conn.set(f"product_stock: {product_id}", new_stock)
    redis_conn.hset("pending_stock_updates", product_id, new_stock)


@shared_task
def flush_redis_stock_to_db():
    redis_conn = get_redis_connection('default')
    pipe = redis_conn.pipeline()
    pipe.hgetall("pending_stock_updates")
    pipe.delete("pending_stock_updates")
    updates, _ = pipe.execute()

    if not updates:
        return

    stock_map = {int(k): int(v) for k, v in updates.items()}

    with transaction.atomic():
        products = list(
            Product.objects.filter(id__in=stock_map).select_for_update()
        )
        for product in products:
            product.stock = stock_map[product.id]
        Product.objects.bulk_update(products, ['stock'])
    return len(products)
