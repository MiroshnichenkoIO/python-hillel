from django.http import JsonResponse
from catalog.services.product_cache_service import ProductCacheService


def product_list(request):
    products = ProductCacheService.get_product_list()

    return JsonResponse({
        "count": len(products),
        "products": products
    })


def product_detail(request, product_id):
    product = ProductCacheService.get_product_detail(product_id)
    if not product:
        return JsonResponse({
            "error": "Product not found"
        },
            status=404)
    return JsonResponse(product)
