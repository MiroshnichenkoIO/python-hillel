import logging

from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
)
from django.db.models import Avg, Count, Q, QuerySet, Sum
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_page
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from cart.forms import CartAddProductForm

from .caching import get_product
from .forms import ProductForm
from .models import Category, Product

logger = logging.getLogger("shop")


def search_products(products: QuerySet, query: str) -> QuerySet:
    """Назва, артикул, штрихкод."""
    return products.filter(
        Q(name__icontains=query)
        | Q(sku__iexact=query)
        | Q(barcodes__code=query)
    ).distinct()


def get_categories() -> QuerySet:
    """Категорії з товарами."""
    products = Product.objects.online().values("pk")
    return (
        Category.objects.filter(products__in=products)
        .annotate(count=Count("products"))
        .order_by("name")
    )


class ProductListView(ListView):
    """Каталог."""

    model = Product
    paginate_by = 12

    def get_queryset(self) -> QuerySet:
        """Пошук."""
        products = Product.objects.online().select_related("category")

        q = self.request.GET.get("q")
        if q:
            products = search_products(products, q)

        category = self.request.GET.get("category")
        if category:
            products = products.filter(category__slug=category)

        return products.order_by("name")

    def get_context_data(self, **kwargs) -> dict:
        """Категорії і час кешу."""
        context = super().get_context_data(**kwargs)
        context["categories"] = get_categories()
        context["cache_ttl"] = settings.CACHE_TTL
        return context


class ProductDetailView(DetailView):
    """Сторінка одного товару з формою додавання в кошик."""

    model = Product

    def get_object(self, queryset: QuerySet | None = None) -> Product:
        """Товар з кешу."""
        try:
            return get_product(self.kwargs["pk"])
        except Product.DoesNotExist:
            raise Http404

    def get_context_data(self, **kwargs) -> dict:
        """Додає в контекст форму вибору кількості."""
        context = super().get_context_data(**kwargs)
        context["cart_form"] = CartAddProductForm()
        context["cache_ttl"] = settings.CACHE_TTL
        return context


class ProductCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, CreateView
):
    """Створення товару, доступне з правом shop.add_product."""

    model = Product
    form_class = ProductForm
    permission_required = "shop.add_product"

    def form_valid(self, form) -> HttpResponse:
        """Пише в лог, хто додав товар."""
        logger.info("%s додав товар %s", self.request.user, form.instance)
        return super().form_valid(form)


class ProductUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, UpdateView
):
    """Редагування товару, доступне з правом shop.change_product."""

    model = Product
    form_class = ProductForm
    permission_required = "shop.change_product"

    def get_queryset(self) -> QuerySet:
        """З цінами."""
        return Product.objects.with_prices()


class ProductDeleteView(
    LoginRequiredMixin, PermissionRequiredMixin, DeleteView
):
    """Видалення товару, доступне з правом shop.delete_product."""

    model = Product
    success_url = reverse_lazy("shop:product_list")
    permission_required = "shop.delete_product"

    def form_valid(self, form) -> HttpResponse:
        """Пише в лог, хто видалив товар."""
        logger.warning("%s видалив товар %s", self.request.user, self.object)
        return super().form_valid(form)


@cache_page(settings.CACHE_TTL, cache="pages")
async def product_list_api(request: HttpRequest) -> JsonResponse:
    """Асинхронно повертає JSON зі списком товарів і пошуком ?q=."""
    products = Product.objects.online().select_related("category")
    q = request.GET.get("q")
    if q:
        products = search_products(products, q)
    data = [
        product
        async for product in products.order_by("name").values(
            "id", "name", "brand", "price", "stock", "category__name"
        )
    ]
    return JsonResponse({"count": len(data), "products": data})


async def product_detail_api(request: HttpRequest, pk: int) -> JsonResponse:
    """Асинхронно повертає JSON одного товару або 404."""
    try:
        product = await sync_to_async(get_product)(pk)
    except Product.DoesNotExist:
        return JsonResponse({"error": _("Товар не знайдено")}, status=404)
    return JsonResponse(
        {
            "id": product.id,
            "name": product.name,
            "brand": product.brand,
            "price": product.price,
            "stock": product.stock,
            "category": product.category.name,
        }
    )


@cache_page(settings.CACHE_TTL, cache="pages")
async def shop_stats_api(request: HttpRequest) -> JsonResponse:
    """Асинхронно рахує кількість товарів, середню ціну і залишок."""
    products_count = await Product.objects.online().acount()
    totals = await Product.objects.online().aaggregate(
        avg_price=Avg("price"), total_stock=Sum("stock")
    )
    categories = [
        category
        async for category in Category.objects.annotate(
            products_count=Count("products")
        ).values("name", "products_count")
    ]
    return JsonResponse(
        {
            "title": _("Статистика магазину"),
            "products_count": products_count,
            "avg_price": totals["avg_price"],
            "total_stock": totals["total_stock"] or 0,
            "categories": categories,
        }
    )


def sentry_debug(request: HttpRequest) -> HttpResponse:
    """Тест Sentry."""
    if not request.user.is_staff:
        raise Http404
    return HttpResponse(1 / 0)
