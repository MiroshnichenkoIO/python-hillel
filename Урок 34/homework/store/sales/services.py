from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from django.contrib.auth.models import AbstractUser
from django.db import transaction
from django.db.models import Case, F, Min, Prefetch, QuerySet, Sum, When
from django.utils import timezone
from django.utils.translation import gettext as _

from clients import fiscal
from shop.models import Product, Warehouse
from shop.services import return_stock, write_off

from .models import Sale, SaleLine, SalePayment, get_cost
from .tasks import send_receipt

EXPORT_DELAY = timedelta(minutes=1)
OFFLINE_DAYS = timedelta(days=7)
MAX_PRICE_DIFF = Decimal("0.2")


class SaleError(Exception):
    """Продаж неможливий."""


def plan_receipt(sale: Sale) -> None:
    """Чек після збереження."""
    transaction.on_commit(lambda: send_receipt.delay(sale.pk), robust=True)


def get_total(lines: list[dict]) -> Decimal:
    """Сума рядків."""
    return sum(
        (get_cost(line["price"], line["quantity"]) for line in lines),
        Decimal("0"),
    )


def add_payments(sale: Sale, payments: list[dict]) -> None:
    """Оплати."""
    if sum(payment["amount"] for payment in payments) != sale.total:
        raise SaleError(
            _("Сума оплати не збігається. До сплати: %(total)s")
            % {"total": sale.total}
        )
    for payment in payments:
        SalePayment.objects.create(sale=sale, **payment)


@transaction.atomic
def create_sale(
    key: UUID, lines: list[dict], payments: list[dict], **fields
) -> tuple[Sale, bool]:
    """Продати і списати."""
    sale, created = Sale.objects.get_or_create(
        key=key, defaults={**fields, "total": get_total(lines)}
    )
    if not created:
        return sale, False

    add_payments(sale, payments)
    for line in sorted(lines, key=lambda line: line["product"].id):
        if not line["product"].is_service:
            product, quantity = line["product"], line["quantity"]
            write_off(product, sale.warehouse, quantity, sale.offline)
        SaleLine.objects.create(sale=sale, **line)
    plan_receipt(sale)
    return sale, True


def add_prices(lines: list[dict], warehouse: Warehouse) -> list[dict]:
    """Ціни складу."""
    ids = [line["product"].id for line in lines]
    products = Product.objects.for_warehouse(warehouse).in_bulk(ids)
    priced = []
    for line in lines:
        product = products.get(line["product"].id)
        if product is None:
            raise SaleError(
                _("Товар не продається: %(name)s")
                % {"name": line["product"].name}
            )
        priced.append({**line, "price": product.price})
    return priced


def sell_at_pos(data: dict, cashier: AbstractUser) -> tuple[Sale, bool]:
    """Продаж на касі."""
    sale = Sale.objects.filter(key=data["key"]).first()
    if sale:
        return sale, False
    if data.get("offline"):
        return sell_offline(data, cashier)
    return create_sale(
        data["key"],
        add_prices(data["lines"], data["warehouse"]),
        data["payments"],
        channel=Sale.Channel.POS,
        warehouse=data["warehouse"],
        cashier=cashier,
    )


def check_offline(data: dict, now: datetime) -> None:
    """Ціни і час каси."""
    if now - data.get("sold_at", now) > OFFLINE_DAYS:
        raise SaleError(_("Продаж без зв'язку застарий"))
    prices = add_prices(data["lines"], data["warehouse"])
    for line, current in zip(data["lines"], prices):
        if abs(line["price"] - current["price"]) > (
            current["price"] * MAX_PRICE_DIFF
        ):
            raise SaleError(
                _("Ціна не збігається з ціною складу: %(name)s")
                % {"name": line["product"].name}
            )


def sell_offline(data: dict, cashier: AbstractUser) -> tuple[Sale, bool]:
    """Продаж без зв'язку."""
    now = timezone.now()
    check_offline(data, now)
    return create_sale(
        data["key"],
        data["lines"],
        data["payments"],
        channel=Sale.Channel.POS,
        warehouse=data["warehouse"],
        cashier=cashier,
        offline=True,
        created_at=min(data.get("sold_at", now), now),
    )


def get_refund_lines(sale: Sale, lines: list[dict]) -> list[dict]:
    """Рядки повернення."""
    originals = {line.id: line for line in sale.lines.all()}
    result = []
    for line in lines:
        original = originals.get(line["line"])
        if original is None or line["quantity"] > original.left:
            raise SaleError(_("Стільки повернути не можна"))
        result.append(
            {
                "original": original,
                "product": original.product,
                "price": original.price,
                "quantity": line["quantity"],
            }
        )
    return result


@transaction.atomic
def refund_sale(
    sale: Sale, data: dict, cashier: AbstractUser
) -> tuple[Sale, bool]:
    """Повернути товар."""
    sale = Sale.objects.select_for_update().get(pk=sale.pk)
    refund = Sale.objects.filter(key=data["key"]).first()
    if refund:
        return refund, False
    if sale.kind != Sale.Kind.SALE or sale.channel != Sale.Channel.POS:
        raise SaleError(_("Повернути можна лише продаж каси"))
    return create_refund(sale, data, cashier), True


def create_refund(
    sale: Sale, data: dict, cashier: AbstractUser | None = None
) -> Sale:
    """Документ повернення."""
    lines = get_refund_lines(sale, data["lines"])
    refund = Sale.objects.create(
        key=data["key"],
        kind=Sale.Kind.REFUND,
        channel=sale.channel,
        warehouse=sale.warehouse,
        cashier=cashier,
        original=sale,
        total=get_total(lines),
    )
    add_payments(refund, [{"method": data["method"], "amount": refund.total}])
    for line in sorted(lines, key=lambda line: line["product"].id):
        if not line["product"].is_service:
            return_stock(line["product"], sale.warehouse, line["quantity"])
        SaleLine.objects.create(sale=refund, **line)
    plan_receipt(refund)
    return refund


def cancel_sale(sale: Sale) -> Sale:
    """Повернути весь продаж сайту."""
    data = {
        "key": uuid4(),
        "method": SalePayment.Method.ONLINE,
        "lines": [
            {"line": line.pk, "quantity": line.quantity}
            for line in sale.lines.all()
        ],
    }
    return create_refund(sale, data)


def close_shift(warehouse: Warehouse, cashier: AbstractUser) -> dict:
    """Закрити зміну."""
    waiting = Sale.objects.filter(
        warehouse=warehouse,
        channel=Sale.Channel.POS,
        fiscal_status=Sale.FiscalStatus.WAITING,
    ).exclude(original__fiscal_status=Sale.FiscalStatus.ERROR)
    if waiting.exists():
        raise SaleError(_("Ще не всі чеки зареєстровано. Зачекайте хвилину"))

    shift = fiscal.get_register(warehouse.code)["shift"]
    is_own = shift is None or shift["cashier"] == cashier.username
    if not is_own and not cashier.has_perm("sales.refund_sale"):
        raise SaleError(
            _("Зміну відкрив інший касир: %(name)s")
            % {"name": shift["cashier"]}
        )
    return fiscal.close_shift(warehouse.code)


def get_today_sales() -> QuerySet[Sale]:
    """Сьогоднішні документи."""
    return Sale.objects.filter(created_at__date=timezone.localdate())


def get_summary(sales: QuerySet[Sale]) -> dict[str, Decimal]:
    """Виручка за способами."""
    totals = dict.fromkeys(SalePayment.Method.values, Decimal("0"))
    for sale in sales:
        sign = -1 if sale.kind == Sale.Kind.REFUND else 1
        for payment in sale.payments.all():
            totals[payment.method] += sign * payment.amount
    return totals


def get_sold(
    product_ids: set[int], after: int
) -> dict[tuple[int, int], Decimal]:
    """Продано після номера."""
    rows = (
        SaleLine.objects.filter(sale_id__gt=after, product_id__in=product_ids)
        .order_by()
        .values_list("product_id", "sale__warehouse_id")
        .annotate(
            sold=Sum(
                Case(
                    When(sale__kind=Sale.Kind.REFUND, then=-F("quantity")),
                    default=F("quantity"),
                )
            )
        )
    )
    return {
        (product_id, warehouse_id): sold
        for product_id, warehouse_id, sold in rows
    }


def get_sales(source: str, after: int) -> QuerySet[Sale]:
    """Продажі для джерела."""
    lines = SaleLine.objects.filter(product__source=source)
    fresh = Sale.objects.filter(
        id__gt=after, recorded_at__gt=timezone.now() - EXPORT_DELAY
    ).aggregate(first=Min("id"))["first"]
    sales = Sale.objects.filter(id__gt=after, lines__in=lines)
    if fresh:
        sales = sales.filter(id__lt=fresh)
    return (
        sales.select_related("warehouse")
        .prefetch_related(Prefetch("lines", lines.select_related("product")))
        .order_by("id")
        .distinct()
    )
