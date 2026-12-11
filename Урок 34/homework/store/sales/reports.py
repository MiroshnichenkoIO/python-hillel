from datetime import date
from decimal import Decimal

from django.db.models import Case, DecimalField, F, QuerySet, Sum, When
from django.db.models.functions import TruncDate

from orders.models import Order
from shop.models import Product, Warehouse

from .models import Sale, SaleLine, SalePayment
from .services import get_summary

ZERO = Decimal("0.00")


def get_period_sales(start: date, end: date) -> QuerySet[Sale]:
    """Документи за період."""
    return Sale.objects.filter(
        created_at__date__gte=start, created_at__date__lte=end
    )


def get_days(sales: QuerySet[Sale]) -> list[dict]:
    """Виручка за днями."""
    amount = Case(
        When(kind=Sale.Kind.REFUND, then=-F("total")),
        default=F("total"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )
    rows = (
        sales.order_by()
        .values_list(TruncDate("created_at"), "channel")
        .annotate(revenue=Sum(amount))
    )
    days = {}
    for day, channel, revenue in rows:
        row = days.setdefault(day, {"pos": ZERO, "online": ZERO})
        row[channel] = revenue
    return [
        {"day": day, **row, "total": row["pos"] + row["online"]}
        for day, row in sorted(days.items(), reverse=True)
    ]


def get_totals(days: list[dict]) -> dict[str, Decimal]:
    """Разом."""
    return {
        name: sum((row[name] for row in days), ZERO)
        for name in ("pos", "online", "total")
    }


def get_payments(sales: QuerySet[Sale]) -> list[dict]:
    """Виручка за видами оплати."""
    totals = get_summary(sales.prefetch_related("payments"))
    return [
        {"name": SalePayment.Method(method).label, "total": total}
        for method, total in totals.items()
    ]


def get_stocks(warehouse: Warehouse) -> list[dict]:
    """Залишки магазину з цінами."""
    products = Product.objects.for_warehouse(warehouse)
    return [
        {"product": product, "cost": product.price * product.stock}
        for product in products.filter(is_service=False).order_by("name")
    ]


def get_order_statuses(orders: QuerySet[Order]) -> list[dict]:
    """Кількість і сума за статусами."""
    rows = {
        status: {"name": label, "count": 0, "total": ZERO}
        for status, label in Order.Status.choices
    }
    for order in orders:
        rows[order.status]["count"] += 1
        rows[order.status]["total"] += order.get_total_cost()
    return list(rows.values())


def get_top_products(
    sales: QuerySet[Sale], limit: int = 10
) -> QuerySet[SaleLine]:
    """Що продається найкраще."""
    quantity = Case(
        When(sale__kind=Sale.Kind.REFUND, then=-F("quantity")),
        default=F("quantity"),
    )
    return (
        SaleLine.objects.filter(sale__in=sales)
        .order_by()
        .values("product__name", "product__unit")
        .annotate(sold=Sum(quantity))
        .order_by("-sold")[:limit]
    )
