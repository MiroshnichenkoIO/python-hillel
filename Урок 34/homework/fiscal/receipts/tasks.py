import logging

from celery import shared_task

from .models import CashRegister, Receipt
from .providers.base import ProviderRejected, ProviderUnavailable
from .services import ShiftError, close_shift, register_receipt

logger = logging.getLogger("receipts")


@shared_task
def register_one(receipt_id: int) -> str:
    """Зареєструвати чек."""
    return register_receipt(receipt_id)


@shared_task
def register_waiting() -> int:
    """Чеки, що чекають."""
    waiting = Receipt.objects.filter(status=Receipt.Status.WAITING)
    ids = list(waiting.order_by("id").values_list("id", flat=True))
    for receipt_id in ids:
        register_receipt(receipt_id)
    return len(ids)


@shared_task
def close_auto_shifts() -> int:
    """Закрити зміни сайту."""
    registers = CashRegister.objects.filter(
        auto_shift=True, shifts__closed_at=None, shifts__isnull=False
    )
    closed = 0
    for register in registers:
        try:
            close_shift(register.code)
            closed += 1
        except (ShiftError, ProviderUnavailable, ProviderRejected) as error:
            logger.error("Зміну не закрито, %s: %s", register, error)
    return closed
