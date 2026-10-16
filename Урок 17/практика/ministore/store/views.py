from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from .models import Product


def product_list(request):
    products = Product.objects.filter(is_active=True).select_related("category")
    category_slug = request.GET.get('category')
    if category_slug:
        products = products.filter(category__slug=category_slug)
    search_query = request.GET.get('q', "").strip()
    if search_query:
        products = products.filter(name__icontains=search_query)

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "store/product_list.html", {
        "page_obj": page_obj,
        "category_slug": category_slug or "",
        "search_query": search_query,
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category"),
        slug=slug,
        is_active=True,
    )
    return render(request, "store/product_detail.html", {
        "product": product,
    })
