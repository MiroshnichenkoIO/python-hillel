from django.conf import settings
from django.core.mail import send_mail
from django.utils.translation import gettext as _

from sales.models import Sale

from .models import Order


def send_order_email(order: Order) -> None:
    """Лист покупцю."""
    message = _(
        "Вітаємо, %(name)s!\n\n"
        "Ваше замовлення №%(id)s створено.\n"
        "Сума: %(total)s грн.\n"
        "Отримання: %(place)s"
    ) % {
        "name": order.first_name,
        "id": order.id,
        "total": order.get_total_cost(),
        "place": order.place,
    }
    if order.pickup:
        message += "\n\n" + _(
            "Назвіть касиру номер замовлення. Оплатити можна в магазині."
        )
    send_mail(
        subject=_("Замовлення №%(id)s") % {"id": order.id},
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[order.email],
    )


def send_receipt_email(sale: Sale) -> None:
    """Чек покупцю."""
    message = _(
        "Вітаємо, %(name)s!\n\n"
        "Замовлення №%(id)s оплачено.\n"
        "Сума: %(total)s грн.\n"
        "Фіскальний номер чека: %(number)s\n"
        "%(url)s"
    ) % {
        "name": sale.order.first_name,
        "id": sale.order.id,
        "total": sale.total,
        "number": sale.fiscal_number,
        "url": sale.fiscal_url,
    }
    send_mail(
        subject=_("Чек до замовлення №%(id)s") % {"id": sale.order.id},
        message=message.strip(),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[sale.order.email],
    )
