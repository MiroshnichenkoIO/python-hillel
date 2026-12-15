import csv
import logging
from datetime import timedelta
from decimal import Decimal
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.db.models import DecimalField, F, Sum
from django.utils import timezone

from sales.models import Sale

from .models import Order, OrderItem
from .utils import send_order_email, send_receipt_email

logger = logging.getLogger("orders")


@shared_task(autoretry_for=(SMTPException,), retry_backoff=True, max_retries=3)
def send_order_email_task(order_id: int) -> str:
    """Лист покупцю."""
    order = Order.objects.get(id=order_id)
    send_order_email(order)
    return order.email


@shared_task(autoretry_for=(SMTPException,), retry_backoff=True, max_retries=3)
def send_receipt_email_task(sale_id: int) -> str:
    """Чек покупцю."""
    sale = Sale.objects.select_related("order").get(id=sale_id)
    send_receipt_email(sale)
    return sale.order.email


@shared_task
def generate_sales_report(days: int = 1) -> dict:
    """Звіт продажів."""
    since = timezone.now() - timedelta(days=days)
    rows = list(
        OrderItem.objects.filter(
            order__paid=True, order__created_at__gte=since
        )
        .exclude(order__status=Order.Status.CANCELED)
        .values("product__name")
        .annotate(
            sold=Sum("quantity"),
            revenue=Sum(
                F("price") * F("quantity"),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            ),
        )
        .order_by("-revenue")
    )

    settings.REPORTS_DIR.mkdir(exist_ok=True)
    path = settings.REPORTS_DIR / f"sales_{timezone.localdate()}.csv"
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["product", "quantity", "total"])
        for row in rows:
            writer.writerow(
                [row["product__name"], row["sold"], row["revenue"]]
            )

    total = sum((row["revenue"] for row in rows), Decimal("0"))
    logger.info("Звіт %s: %s товарів, %s грн", path.name, len(rows), total)
    return {"file": path.name, "products": len(rows), "total": str(total)}
