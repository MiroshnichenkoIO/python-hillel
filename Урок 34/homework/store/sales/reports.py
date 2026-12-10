from datetime import date
from decimal import Decimal

from django.db.models import Case, DecimalField, F, QuerySet, Sum, When
from django.db.models.functions import TruncDate

from .models import Sale, SaleLine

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
