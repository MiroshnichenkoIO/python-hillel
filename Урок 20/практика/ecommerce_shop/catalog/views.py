from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from .models import Product


def product_list(request: HttpRequest) -> HttpResponse:
    """Catalog"""
    products = Product.objects.filter(is_active=True).select_related('category')
    return render(request, 'catalog/product_list.html', {'products': products})
