import logging

from clients import fiscal
from orders.tasks import send_receipt_email_task

from .models import Sale

logger = logging.getLogger("sales")

SITE_REGISTER = "site"


def get_register_code(sale: Sale) -> str:
    """Каса продажу."""
    if sale.channel == Sale.Channel.ONLINE:
        return SITE_REGISTER
    return sale.warehouse.code


def get_receipt_data(sale: Sale) -> dict:
    """Чек для сервісу."""
    return {
        "key": str(sale.key),
        "register": get_register_code(sale),
        "kind": sale.kind,
        "original": str(sale.original.key) if sale.original else None,
        "number": sale.pk,
        "cashier": sale.cashier.username if sale.cashier else "",
        "lines": [
            {
                "code": line.product.code or str(line.product.pk),
                "name": line.product.name,
                "price": str(line.price),
                "quantity": str(line.quantity),
            }
            for line in sale.lines.select_related("product")
        ],
        "payments": [
            {"method": payment.method, "amount": str(payment.amount)}
            for payment in sale.payments.all()
        ],
    }


def register_sale(sale_id: int) -> str:
    """Зареєструвати чек."""
    sale = Sale.objects.select_related("warehouse", "cashier", "original").get(
        pk=sale_id
    )
    if sale.fiscal_status == Sale.FiscalStatus.DONE:
        return sale.fiscal_status
    if sale.original and not sale.original.fiscal_number:
        return Sale.FiscalStatus.WAITING

    try:
        receipt = fiscal.send_receipt(get_receipt_data(sale))
    except fiscal.FiscalError as error:
        receipt = {"status": Sale.FiscalStatus.ERROR, "message": str(error)}

    status = receipt["status"]
    if status == Sale.FiscalStatus.ERROR and sale.fiscal_status != status:
        logger.error("Чек %s: %s", sale.pk, receipt["message"])
    updated = (
        Sale.objects.filter(pk=sale_id)
        .exclude(fiscal_status=Sale.FiscalStatus.DONE)
        .update(
            fiscal_status=status,
            fiscal_number=receipt.get("fiscal_number", ""),
            fiscal_url=receipt.get("url", ""),
        )
    )
    if updated and sale.order and status == Sale.FiscalStatus.DONE:
        send_receipt_email_task.delay(sale_id)
    return status
