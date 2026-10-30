from django.contrib.messages.context_processors import messages
from django.core.mail import send_mail
from django.conf import settings


def send_order_confirmation_email(order):
    subject = f'Замовлення №{order.id} успішно оформлено'
    message = (
        f"Вітаю, {order.first_name} {order.last_name}!\n\n"
        f"Дякуємо за ваше замовлення №{order.id}.\n"
        f"Загальна вартість: {order.get_global_cost()} грн.\n"
        f"Адреса доставки: {order.city}, {order.address} \n\n"
        f"Ми зв'яжемося з Вами найближчим часом!"
    )
    recipient_list = [order.email]

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipient_list,
            fail_silently=False,
        )
        return True
    except Exception as ex:
        print(f"Помилка відправки емейла: {ex}")
        return False
