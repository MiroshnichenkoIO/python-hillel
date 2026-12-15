import logging
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import (
    CashOperation,
    CashRegister,
    Receipt,
    ReceiptLine,
    ReceiptPayment,
    Shift,
    get_cost,
)
from .providers import get_provider
from .providers.base import ProviderRejected, ProviderUnavailable

logger = logging.getLogger("receipts")


class ShiftError(Exception):
    """Зі зміною щось не так."""


def lock_register(code: str) -> CashRegister:
    """Каса лише для нас."""
    registers = CashRegister.objects.select_for_update(no_key=True)
    return registers.get(code=code)


def get_open_shift(register: CashRegister) -> Shift | None:
    """Відкрита зміна."""
    return register.shifts.filter(closed_at=None).first()


@transaction.atomic
def open_shift(code: str, cashier: str = "") -> Shift:
    """Відкрити зміну."""
    register = lock_register(code)
    shift = get_open_shift(register)
    if shift is None:
        last = register.shifts.first()
        shift = Shift.objects.create(
            register=register,
            cashier=cashier,
            cash_start=get_totals(last)["cash_left"] if last else 0,
        )
        get_provider(register).open_shift(shift)
        logger.info("Зміну %s відкрито", shift)
    return shift


@transaction.atomic
def close_shift(code: str) -> Shift:
    """Закрити зміну."""
    register = lock_register(code)
    shift = get_open_shift(register)
    if shift is None:
        raise ShiftError(_("Зміну вже закрито"))
    if register.receipts.filter(status=Receipt.Status.WAITING).exists():
        raise ShiftError(_("Ще не всі чеки зареєстровано"))
    get_provider(register).close_shift(shift)
    shift.closed_at = timezone.now()
    shift.save(update_fields=["closed_at"])
    logger.info("Зміну %s закрито", shift)
    return shift


@transaction.atomic
def move_cash(code: str, data: dict) -> Shift:
    """Внести або вилучити готівку."""
    shift = get_open_shift(lock_register(code))
    if shift is None:
        raise ShiftError(_("Зміну ще не відкрито"))
    if CashOperation.objects.filter(key=data["key"]).exists():
        return shift
    cash_left = get_totals(shift)["cash_left"]
    if data["kind"] == CashOperation.Kind.OUT and data["amount"] > cash_left:
        raise ShiftError(_("Готівки в касі лише %(sum)s") % {"sum": cash_left})
    operation = CashOperation.objects.create(shift=shift, **data)
    get_provider(shift.register).move_cash(operation)
    logger.info("%s, зміна %s", operation, shift)
    return shift


def get_totals(shift: Shift) -> dict[str, Decimal | int]:
    """Підсумки зміни."""
    receipts = shift.receipts.filter(
        status=Receipt.Status.DONE
    ).prefetch_related("payments")
    totals = dict.fromkeys(
        ["sales", "refunds", *ReceiptPayment.Method.values], Decimal("0.00")
    )
    for receipt in receipts:
        is_refund = receipt.kind == Receipt.Kind.REFUND
        totals["refunds" if is_refund else "sales"] += receipt.total
        for payment in receipt.payments.all():
            totals[payment.method] += (
                -payment.amount if is_refund else payment.amount
            )
    cash = {"cash_in": Decimal("0.00"), "cash_out": Decimal("0.00")}
    for operation in shift.cash_operations.all():
        cash[f"cash_{operation.kind}"] += operation.amount
    cash_left = (
        shift.cash_start + totals["cash"] + cash["cash_in"] - cash["cash_out"]
    )
    return {
        "receipts": len(receipts),
        **totals,
        "cash_start": shift.cash_start,
        **cash,
        "cash_left": cash_left,
    }


@transaction.atomic
def create_receipt(
    key: UUID, lines: list[dict], payments: list[dict], **fields
) -> tuple[Receipt, bool]:
    """Прийняти чек."""
    total = sum(get_cost(line["price"], line["quantity"]) for line in lines)
    receipt, created = Receipt.objects.get_or_create(
        key=key, defaults={**fields, "total": total}
    )
    if created:
        for line in lines:
            ReceiptLine.objects.create(receipt=receipt, **line)
        for payment in payments:
            ReceiptPayment.objects.create(receipt=receipt, **payment)
    return receipt, created


def find_shift(register: CashRegister) -> Shift:
    """Зміна для чека."""
    shift = get_open_shift(register)
    if shift:
        return shift
    if register.auto_shift:
        return open_shift(register.code)
    raise ShiftError(_("Зміну ще не відкрито"))


def send_to_provider(receipt: Receipt) -> None:
    """Звернутись до ПРРО."""
    try:
        result = get_provider(receipt.register).send_receipt(receipt)
    except ProviderUnavailable as error:
        receipt.message = str(error)
        logger.warning("%s: ПРРО не відповідає, %s", receipt, error)
    except ProviderRejected as error:
        receipt.status = Receipt.Status.ERROR
        receipt.message = str(error)
        logger.error("%s: ПРРО відмовив, %s", receipt, error)
    else:
        receipt.status = Receipt.Status.DONE
        receipt.message = ""
        receipt.fiscal_number = result.number
        receipt.url = result.url
    receipt.attempts.create(
        success=receipt.status == Receipt.Status.DONE,
        message=receipt.message,
    )


@transaction.atomic
def register_receipt(receipt_id: int) -> str:
    """Зареєструвати чек."""
    receipt = Receipt.objects.select_related("register").get(pk=receipt_id)
    register = lock_register(receipt.register.code)
    receipt.refresh_from_db()
    if receipt.status != Receipt.Status.WAITING:
        return receipt.status
    try:
        receipt.shift = find_shift(register)
    except (ShiftError, ProviderUnavailable, ProviderRejected) as error:
        receipt.message = str(error)
    else:
        send_to_provider(receipt)
    receipt.save()
    return receipt.status


def retry_receipt(receipt: Receipt) -> None:
    """Повернути в чергу."""
    Receipt.objects.filter(pk=receipt.pk, status=Receipt.Status.ERROR).update(
        status=Receipt.Status.WAITING
    )
