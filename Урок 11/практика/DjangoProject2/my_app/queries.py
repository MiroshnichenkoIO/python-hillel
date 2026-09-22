from django.db.models import Exists, F, OuterRef, Q, QuerySet, Sum
from django.db.models.functions import Coalesce

from .models import Product, WarehouseStock


def products_to_watch() -> QuerySet:
    """Задача 1."""
    in_kyiv = WarehouseStock.objects.filter(
        product=OuterRef("pk"), warehouse__city="Київ", quantity__gt=0
    )
    return (
        Product.active_objects.annotate(
            free_total=Coalesce(
                Sum(F("stocks__quantity") - F("stocks__reserved_quantity")), 0
            ),
            in_kyiv=Exists(in_kyiv),
        )
        .filter(Q(free_total__lt=5) | Q(base_price__gt=2000), in_kyiv=True)
        .order_by("sku")
    )
