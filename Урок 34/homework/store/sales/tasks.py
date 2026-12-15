import logging

from celery import Task, shared_task
from django.db.models import Case, When

from clients.fiscal import FiscalUnavailable

from .models import Sale
from .receipts import register_sale

logger = logging.getLogger("sales")


@shared_task(bind=True, max_retries=5, default_retry_delay=2)
def send_receipt(self: Task, sale_id: int) -> str:
    """Надіслати чек."""
    try:
        status = register_sale(sale_id)
    except FiscalUnavailable:
        return Sale.FiscalStatus.WAITING
    is_last = self.request.retries >= self.max_retries
    if status == Sale.FiscalStatus.WAITING and not is_last:
        raise self.retry()
    return status


@shared_task
def send_waiting_receipts() -> int:
    """Надіслати всі, що чекають."""
    sales = Sale.objects.exclude(fiscal_status=Sale.FiscalStatus.DONE)
    errors_last = Case(
        When(fiscal_status=Sale.FiscalStatus.ERROR, then=1), default=0
    )
    sales = sales.order_by(errors_last, "id")
    sent = 0
    for sale_id in list(sales.values_list("id", flat=True)):
        try:
            register_sale(sale_id)
        except FiscalUnavailable:
            break
        sent += 1
    return sent
