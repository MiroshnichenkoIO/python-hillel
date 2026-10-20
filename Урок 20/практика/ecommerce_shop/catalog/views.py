from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from .models import Category, Product


def product_list(request: HttpRequest, category_slug: str | None = None) -> HttpResponse:
    """Catalog"""
    products = Product.objects.filter(is_active=True).select_related('category')
    category = None
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category__in=[category, *category.children.all()])
    context = {'products': products, 'category': category, 'categories': Category.objects.filter(parent=None)}
    return render(request, 'catalog/product_list.html', context)
