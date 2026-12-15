from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def get_cost(price: Decimal, quantity: Decimal) -> Decimal:
    """Вартість до копійки."""
    return (price * quantity).quantize(Decimal("0.01"), ROUND_HALF_UP)


class CashRegister(models.Model):
    """Каса."""

    class Provider(models.TextChoices):
        """Хто реєструє чеки."""

        FAKE = "fake", _("навчальний ПРРО")
        CHECKBOX = "checkbox", "Checkbox"

    code = models.CharField(_("код"), max_length=20, unique=True)
    name = models.CharField(_("назва"), max_length=100)
    provider = models.CharField(
        _("ПРРО"),
        max_length=20,
        choices=Provider.choices,
        default=Provider.FAKE,
    )
    auto_shift = models.BooleanField(
        _("зміна відкривається сама"), default=False
    )

    class Meta:
        ordering = ["name"]
        verbose_name = _("каса")
        verbose_name_plural = _("каси")
        constraints = [
            models.UniqueConstraint(
                fields=["provider"],
                condition=models.Q(provider="checkbox"),
                name="one_checkbox_register",
                violation_error_message=_(
                    "Checkbox уже підключено до іншої каси"
                ),
            ),
        ]

    def __str__(self) -> str:
        """Назва."""
        return self.name


class Shift(models.Model):
    """Зміна."""

    register = models.ForeignKey(
        CashRegister,
        on_delete=models.PROTECT,
        related_name="shifts",
        verbose_name=_("каса"),
    )
    cashier = models.CharField(_("касир"), max_length=150, blank=True)
    opened_at = models.DateTimeField(_("відкрито"), auto_now_add=True)
    closed_at = models.DateTimeField(_("закрито"), null=True, blank=True)
    cash_start = models.DecimalField(
        _("готівка на початок"), max_digits=12, decimal_places=2, default=0
    )

    class Meta:
        ordering = ["-id"]
        verbose_name = _("зміна")
        verbose_name_plural = _("зміни")
        constraints = [
            models.UniqueConstraint(
                fields=["register"],
                condition=models.Q(closed_at=None),
                name="one_open_shift",
            ),
        ]

    def __str__(self) -> str:
        """Номер і каса."""
        return f"№{self.pk}, {self.register}"


class CashOperation(models.Model):
    """Внесення або вилучення готівки."""

    class Kind(models.TextChoices):
        """Вид операції."""

        IN = "in", _("службове внесення")
        OUT = "out", _("службова видача")

    key = models.UUIDField(_("ключ"), unique=True)
    shift = models.ForeignKey(
        Shift,
        on_delete=models.PROTECT,
        related_name="cash_operations",
        verbose_name=_("зміна"),
    )
    kind = models.CharField(_("вид"), max_length=10, choices=Kind.choices)
    amount = models.DecimalField(_("сума"), max_digits=12, decimal_places=2)
    cashier = models.CharField(_("касир"), max_length=150)
    comment = models.CharField(_("коментар"), max_length=200, blank=True)
    created_at = models.DateTimeField(_("створено"), auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = _("операція з готівкою")
        verbose_name_plural = _("операції з готівкою")

    def __str__(self) -> str:
        """Вид і сума."""
        return f"{self.get_kind_display()}: {self.amount}"


class Receipt(models.Model):
    """Чек."""

    class Kind(models.TextChoices):
        """Вид чека."""

        SALE = "sale", _("продаж")
        REFUND = "refund", _("повернення")

    class Status(models.TextChoices):
        """Стан реєстрації."""

        WAITING = "waiting", _("очікує")
        DONE = "done", _("зареєстровано")
        ERROR = "error", _("помилка")

    key = models.UUIDField(_("ключ"), unique=True)
    register = models.ForeignKey(
        CashRegister,
        on_delete=models.PROTECT,
        related_name="receipts",
        verbose_name=_("каса"),
    )
    shift = models.ForeignKey(
        Shift,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="receipts",
        verbose_name=_("зміна"),
    )
    kind = models.CharField(_("вид"), max_length=10, choices=Kind.choices)
    original = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="refunds",
        verbose_name=_("первинний чек"),
    )
    number = models.PositiveIntegerField(_("номер продажу"))
    cashier = models.CharField(_("касир"), max_length=150, blank=True)
    total = models.DecimalField(_("сума"), max_digits=12, decimal_places=2)
    status = models.CharField(
        _("стан"),
        max_length=10,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    message = models.CharField(_("повідомлення"), max_length=300, blank=True)
    fiscal_number = models.CharField(
        _("фіскальний номер"), max_length=50, blank=True
    )
    url = models.URLField(_("посилання на чек"), blank=True)
    created_at = models.DateTimeField(_("створено"), auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = _("чек")
        verbose_name_plural = _("чеки")

    def __str__(self) -> str:
        """Вид і номер."""
        return f"{self.get_kind_display()} №{self.number}"


class ReceiptLine(models.Model):
    """Рядок чека."""

    receipt = models.ForeignKey(
        Receipt,
        on_delete=models.CASCADE,
        related_name="lines",
        verbose_name=_("чек"),
    )
    code = models.CharField(_("код"), max_length=50)
    name = models.CharField(_("назва"), max_length=200)
    price = models.DecimalField(_("ціна"), max_digits=10, decimal_places=2)
    quantity = models.DecimalField(
        _("кількість"), max_digits=12, decimal_places=3
    )

    class Meta:
        ordering = ["id"]
        verbose_name = _("рядок чека")
        verbose_name_plural = _("рядки чека")

    def __str__(self) -> str:
        """Рядок."""
        return f"{self.name} x {self.quantity}"

    @property
    def cost(self) -> Decimal:
        """Вартість."""
        return get_cost(self.price, self.quantity)


class ReceiptPayment(models.Model):
    """Оплата."""

    class Method(models.TextChoices):
        """Спосіб оплати."""

        CASH = "cash", _("готівка")
        CARD = "card", _("картка")
        ONLINE = "online", _("оплата на сайті")

    receipt = models.ForeignKey(
        Receipt,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name=_("чек"),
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


class FiscalAttempt(models.Model):
    """Звернення до ПРРО."""

    receipt = models.ForeignKey(
        Receipt,
        on_delete=models.CASCADE,
        related_name="attempts",
        verbose_name=_("чек"),
    )
    success = models.BooleanField(_("успішно"))
    message = models.CharField(_("повідомлення"), max_length=300, blank=True)
    created_at = models.DateTimeField(_("час"), auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = _("звернення до ПРРО")
        verbose_name_plural = _("звернення до ПРРО")

    def __str__(self) -> str:
        """Час і результат."""
        time = timezone.localtime(self.created_at)
        return f"{time:%d.%m.%Y %H:%M:%S} {self.message or 'OK'}"
