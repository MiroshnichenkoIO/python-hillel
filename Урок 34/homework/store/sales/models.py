from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from shop.models import Product, Warehouse


def get_cost(price: Decimal, quantity: Decimal) -> Decimal:
    """Вартість до копійки."""
    return (price * quantity).quantize(Decimal("0.01"), ROUND_HALF_UP)


class Sale(models.Model):
    """Продаж або повернення."""

    class Kind(models.TextChoices):
        """Вид документа."""

        SALE = "sale", _("продаж")
        REFUND = "refund", _("повернення")

    class Channel(models.TextChoices):
        """Де продали."""

        ONLINE = "online", _("сайт")
        POS = "pos", _("каса")

    class FiscalStatus(models.TextChoices):
        """Стан чека."""

        WAITING = "waiting", _("очікує")
        DONE = "done", _("зареєстровано")
        ERROR = "error", _("помилка")

    key = models.UUIDField(_("ключ"), unique=True, default=uuid4)
    kind = models.CharField(
        _("вид"), max_length=10, choices=Kind.choices, default=Kind.SALE
    )
    channel = models.CharField(
        _("канал"), max_length=10, choices=Channel.choices
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="sales",
        verbose_name=_("склад"),
    )
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sales",
        verbose_name=_("касир"),
    )
    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sale",
        verbose_name=_("замовлення"),
    )
    original = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="refunds",
        verbose_name=_("первинний продаж"),
    )
    total = models.DecimalField(_("сума"), max_digits=12, decimal_places=2)
    fiscal_status = models.CharField(
        _("стан чека"),
        max_length=10,
        choices=FiscalStatus.choices,
        default=FiscalStatus.WAITING,
        db_index=True,
    )
    fiscal_number = models.CharField(
        _("фіскальний номер"), max_length=50, blank=True
    )
    fiscal_url = models.URLField(_("посилання на чек"), blank=True)
    offline = models.BooleanField(_("без зв'язку"), default=False)
    created_at = models.DateTimeField(
        _("створено"), default=timezone.now, db_index=True
    )
    recorded_at = models.DateTimeField(
        _("записано"), default=timezone.now, editable=False
    )

    class Meta:
        ordering = ["-id"]
        verbose_name = _("продаж")
        verbose_name_plural = _("продажі")
        permissions = [("refund_sale", _("Може робити повернення"))]

    def __str__(self) -> str:
        """Вид і номер."""
        return f"{self.get_kind_display()} №{self.pk}"


class SaleLine(models.Model):
    """Рядок продажу."""

    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="lines",
        verbose_name=_("продаж"),
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="sale_lines",
        verbose_name=_("товар"),
    )
    original = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="refunds",
        verbose_name=_("первинний рядок"),
    )
    price = models.DecimalField(_("ціна"), max_digits=10, decimal_places=2)
    quantity = models.DecimalField(
        _("кількість"), max_digits=12, decimal_places=3
    )

    class Meta:
        ordering = ["id"]
        verbose_name = _("рядок продажу")
        verbose_name_plural = _("рядки продажу")

    def __str__(self) -> str:
        """Рядок."""
        return f"{self.product} x {self.quantity}"

    @property
    def cost(self) -> Decimal:
        """Вартість."""
        return get_cost(self.price, self.quantity)

    @property
    def left(self) -> Decimal:
        """Ще можна повернути."""
        return self.quantity - sum(
            (line.quantity for line in self.refunds.all()), Decimal("0")
        )


class SalePayment(models.Model):
    """Оплата."""

    class Method(models.TextChoices):
        """Спосіб оплати."""

        CASH = "cash", _("готівка")
        CARD = "card", _("картка")
        ONLINE = "online", _("оплата на сайті")

    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name=_("продаж"),
    )
    method = models.CharField(
        _("спосіб"), max_length=10, choices=Method.choices
    )
    amount = models.DecimalField(_("сума"), max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = _("оплата")
        verbose_name_plural = _("оплати")

    def __str__(self) -> str:
        """Спосіб і сума."""
        return f"{self.get_method_display()}: {self.amount}"
