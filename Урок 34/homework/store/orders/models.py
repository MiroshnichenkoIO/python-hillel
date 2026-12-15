from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from shop.models import Product, Warehouse


class Order(models.Model):
    """Замовлення."""

    class Payment(models.TextChoices):
        """Вид оплати."""

        CARD = "card", _("карткою")
        CASH = "cash", _("готівкою")

    class Status(models.TextChoices):
        """Де замовлення."""

        NEW = "new", _("нове")
        PAID = "paid", _("оплачене")
        SENT = "sent", _("у кур'єра")
        DONE = "done", _("видане")
        CANCELED = "canceled", _("скасоване")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name=_("користувач"),
    )
    first_name = models.CharField(_("ім'я"), max_length=50)
    last_name = models.CharField(_("прізвище"), max_length=50)
    email = models.EmailField(_("email"))
    pickup = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name=_("магазин самовивозу"),
    )
    city = models.CharField(_("місто"), max_length=100, blank=True)
    address = models.CharField(_("адреса"), max_length=250, blank=True)
    payment = models.CharField(
        _("вид оплати"),
        max_length=10,
        choices=Payment.choices,
        default=Payment.CARD,
    )
    status = models.CharField(
        _("статус"),
        max_length=10,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True,
    )
    created_at = models.DateTimeField(_("створено"), auto_now_add=True)
    paid = models.BooleanField(_("оплачено"), default=False)
    problem = models.BooleanField(
        _("проблемне"),
        default=False,
        help_text=_(
            "Поверніть гроші: товару вже немає, замовлення скасовано "
            "або оплачено двічі"
        ),
    )
    issued_at = models.DateTimeField(_("видано"), null=True, blank=True)
    stripe_id = models.CharField(_("id у Stripe"), max_length=250, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("замовлення")
        verbose_name_plural = _("замовлення")

    def __str__(self) -> str:
        """Номер."""
        return _("Замовлення №%(id)s") % {"id": self.id}

    @property
    def place(self) -> str:
        """Де отримати."""
        if self.pickup:
            return _("самовивіз, %(name)s") % {"name": self.pickup}
        return f"{self.city}, {self.address}"

    def get_total_cost(self) -> Decimal:
        """Сума."""
        return sum(
            (item.get_cost() for item in self.items.all()), Decimal("0")
        )


class OrderItem(models.Model):
    """Рядок замовлення."""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name=_("замовлення"),
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
        verbose_name=_("товар"),
    )
    price = models.DecimalField(_("ціна"), max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(_("кількість"), default=1)

    class Meta:
        verbose_name = _("рядок замовлення")
        verbose_name_plural = _("рядки замовлення")

    def __str__(self) -> str:
        """Рядок."""
        return f"{self.product} x {self.quantity}"

    def get_cost(self) -> Decimal:
        """Вартість."""
        return self.price * self.quantity
