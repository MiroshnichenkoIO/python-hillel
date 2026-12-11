import django_filters

from orders.models import Order
from shop.models import Product


class ProductFilter(django_filters.FilterSet):
    """Фільтр товарів."""

    name = django_filters.CharFilter(
        field_name="name", lookup_expr="icontains"
    )
    brand = django_filters.CharFilter(
        field_name="brand", lookup_expr="icontains"
    )
    min_price = django_filters.NumberFilter(
        field_name="price", lookup_expr="gte"
    )
    max_price = django_filters.NumberFilter(
        field_name="price", lookup_expr="lte"
    )
    category = django_filters.CharFilter(field_name="category__slug")
    barcode = django_filters.CharFilter(field_name="barcodes__code")
    in_stock = django_filters.BooleanFilter(method="filter_in_stock")

    class Meta:
        model = Product
        fields = ["name", "brand", "category"]

    def filter_in_stock(self, queryset, name: str, value: bool):
        """Є на складі."""
        if value:
            return queryset.filter(stock__gt=0)
        return queryset.filter(stock=0)


class OrderFilter(django_filters.FilterSet):
    """Фільтр замовлень."""

    created_after = django_filters.DateFilter(
        field_name="created_at", lookup_expr="date__gte"
    )
    created_before = django_filters.DateFilter(
        field_name="created_at", lookup_expr="date__lte"
    )

    class Meta:
        model = Order
        fields = ["paid", "status", "city"]
