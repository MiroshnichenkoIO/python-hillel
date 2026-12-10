import logging
from uuid import uuid4

from django.db import transaction

from sales.models import Sale, SalePayment
from sales.services import create_sale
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


def check_lines(lines: list[dict]) -> None:
    """Чи все є."""
    warehouse = get_online_warehouse()
    for line in lines:
        check_stock(line["product"], warehouse, line["quantity"])


def add_items(order: Order, lines: list[dict]) -> None:
    """Записати рядки."""
    check_lines(lines)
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
        warehouse=get_online_warehouse(),
        order=order,
    )


@transaction.atomic
def pay_order(order_id: int) -> None:
    """Оплатити і списати."""
    orders = Order.objects.select_for_update()
    order = orders.filter(pk=order_id, paid=False).first()
    if order is None:
        return

    order.paid = True
    try:
        with transaction.atomic():
            sell_order(order)
        logger.info("Замовлення %s оплачено", order.pk)
    except OutOfStockError as error:
        order.problem = True
        logger.error("Замовлення %s: немає товару %s", order.pk, error)
    order.save(update_fields=["paid", "problem"])
