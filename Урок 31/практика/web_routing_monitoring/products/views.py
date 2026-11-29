from django.http import JsonResponse
from django.urls import reverse, resolve


def home(request):
    return JsonResponse({'message': 'Welcome to Web Routing Monitoring API!',
                         "version": "1.0",
                         "status": "running"})


def product_list(request):
    products = [
        {"id": 1, "name": "Laptop", "price": 1500},
        {"id": 2, "name": "Smartphone", "price": 800},
        {"id": 3, "name": "Monitor", "price": 400},
    ]
    return JsonResponse({
        "count": len(products),
        "products": products,
    })


def product_detail(request, product_id):
    products = {
        1: {"id": 1, "name": "Laptop", "price": 1500},
        2: {"id": 2, "name": "Smartphone", "price": 800},
        3: {"id": 3, "name": "Monitor", "price": 400},
    }
    product = products.get(product_id)
    if not product:
        return JsonResponse(
            {"error": "Product not found"},
            status=404,
        )
    return JsonResponse(product)


def product_search(request):
    query = request.GET.get("q", "")
    return JsonResponse({
        "query": query,
        "message": f"Searching products by: {query}"
    })


def routing_demo(request):
    urls = {
        "home": reverse("products:home"),
        "product_list": reverse("products:list"),
        "product_search": reverse("products:search"),
        "product_detail": reverse("products:detail", kwargs={"product_id": 10}),
    }
    return JsonResponse({
        "message": "URL Routing Demo",
        "generated_urls": urls,
    })


def resolve_demo(request):
    path_to_resolve = '/products/15/'
    match = resolve(path_to_resolve)
    return JsonResponse({
        'path': path_to_resolve,
        'view_name': match.view_name,
        'url_name': match.url_name,
        'namespace': match.namespace,
        'kwargs': match.kwargs
    })


def sentry_test(request):
    division_by_zero = 1 / 0
    return JsonResponse({"result": division_by_zero})
