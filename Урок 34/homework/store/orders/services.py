import logging
from uuid import uuid4

from django.contrib.auth.models import AbstractUser
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from sales.models import Sale, SalePayment
from sales.services import SaleError, cancel_sale, create_sale
from shop.models import Warehouse
from shop.services import OutOfStockError, check_stock, get_online_warehouse

from .models import Order, OrderItem

logger = logging.getLogger("orders")


def get_lines(order: Order) -> list[dict]:
    """Рядки замовлення."""
    return [
        {
            "product": item.product,
            "price": item.price,
            "quantity": item.quantity,
        }
        for item in order.items.select_related("product")
    ]


def get_warehouse(order: Order) -> Warehouse:
    """Звідки списати."""
    return order.pickup or get_online_warehouse()


def check_lines(order: Order, lines: list[dict]) -> None:
    """Чи все є."""
    warehouse = get_warehouse(order)
    for line in lines:
        check_stock(line["product"], warehouse, line["quantity"])


def add_items(order: Order, lines: list[dict]) -> None:
    """Записати рядки."""
    check_lines(order, lines)
    for line in lines:
        OrderItem.objects.create(order=order, **line)


def sell_order(order: Order) -> None:
    """Продаж за замовленням."""
    payment = {
        "method": SalePayment.Method.ONLINE,
        "amount": order.get_total_cost(),
    }
    create_sale(
        uuid4(),
        get_lines(order),
        [payment],
        channel=Sale.Channel.ONLINE,
        warehouse=get_warehouse(order),
        order=order,
    )


def check_double_payment(order: Order) -> None:
    """Чи не оплачено ще й на касі."""
    if Sale.objects.filter(order=order, channel=Sale.Channel.POS).exists():
        order.problem = True
        order.save(update_fields=["problem"])
        logger.error("Замовлення %s оплачено двічі", order.pk)


@transaction.atomic
def pay_order(order_id: int) -> None:
    """Оплатити і списати."""
    order = Order.objects.select_for_update().filter(pk=order_id).first()
    if order is None:
        return
    if order.paid:
        check_double_payment(order)
        return
    if order.status == Order.Status.CANCELED:
        order.paid = True
        order.problem = True
        order.save(update_fields=["paid", "problem"])
        logger.error("Оплачено скасоване замовлення %s", order.pk)
        return

    order.paid = True
    order.status = Order.Status.PAID
    try:
        with transaction.atomic():
            sell_order(order)
        logger.info("Замовлення %s оплачено", order.pk)
    except OutOfStockError as error:
        order.problem = True
        logger.error("Замовлення %s: немає товару %s", order.pk, error)
    order.save(update_fields=["paid", "status", "problem"])


def finish_order(order: Order) -> None:
    """Видано покупцю."""
    order.status = Order.Status.DONE
    order.issued_at = timezone.now()
    order.save(update_fields=["paid", "status", "issued_at"])


@transaction.atomic
def pay_at_pos(
    order: Order, data: dict, cashier: AbstractUser
) -> tuple[Sale, bool]:
    """Оплатити на касі і видати."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    sale = Sale.objects.filter(key=data["key"]).first()
    if sale:
        return sale, False
    if order.paid:
        raise SaleError(_("Замовлення вже оплачено"))
    if order.status == Order.Status.CANCELED:
        raise SaleError(_("Замовлення скасовано"))

    order.paid = True
    finish_order(order)
    return create_sale(
        data["key"],
        get_lines(order),
        data["payments"],
        channel=Sale.Channel.POS,
        warehouse=order.pickup,
        cashier=cashier,
        order=order,
    )


def check_paid(order: Order) -> None:
    """Чи можна віддати."""
    if order.status == Order.Status.CANCELED:
        raise SaleError(_("Замовлення скасовано"))
    if order.status == Order.Status.DONE:
        raise SaleError(_("Замовлення вже видано"))
    if not order.paid:
        raise SaleError(_("Замовлення ще не оплачено"))
    if order.problem:
        raise SaleError(_("Проблемне замовлення. Покличте менеджера"))


@transaction.atomic
def issue_order(order: Order) -> Order:
    """Видати оплачене."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    check_paid(order)
    if order.pickup is None and order.status != Order.Status.SENT:
        raise SaleError(_("Спочатку передайте замовлення кур'єру"))
    finish_order(order)
    return order


@transaction.atomic
def send_by_courier(order: Order) -> None:
    """Передати кур'єру."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    check_paid(order)
    if order.pickup:
        raise SaleError(_("Це самовивіз: замовлення видає каса"))
    if order.status != Order.Status.PAID:
        raise SaleError(_("Замовлення вже в кур'єра"))
    order.status = Order.Status.SENT
    order.save(update_fields=["status"])


@transaction.atomic
def cancel_order(order: Order) -> Order:
    """Скасувати і повернути товар."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status not in (Order.Status.NEW, Order.Status.PAID):
        raise SaleError(_("Скасувати можна лише до відправлення чи видачі"))
    sale = Sale.objects.filter(order=order).first()
    if sale:
        cancel_sale(sale)
    order.status = Order.Status.CANCELED
    order.problem = order.paid
    order.save(update_fields=["status", "problem"])
    logger.info("Замовлення %s скасовано", order.pk)
    return order
