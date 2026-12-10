from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


class ImportBatch(models.Model):
    """Пакет JSON."""

    class Mode(models.TextChoices):
        """Режим."""

        DELTA = "delta", _("зміни")
        FULL = "full", _("повний набір")

    class Status(models.TextChoices):
        """Стан."""

        WAITING = "waiting", _("очікує")
        DONE = "done", _("завантажено")
        FAILED = "failed", _("помилка")

    batch_id = models.UUIDField(_("номер пакета"), unique=True)
    source = models.CharField(_("джерело"), max_length=50)
    mode = models.CharField(
        _("режим"), max_length=10, choices=Mode.choices, default=Mode.DELTA
    )
    generated_at = models.DateTimeField(_("сформовано"), null=True, blank=True)
    sales_received_to = models.PositiveBigIntegerField(
        _("враховано продажі до"), null=True, blank=True
    )
    payload = models.JSONField(_("дані"), default=dict)
    result = models.JSONField(_("результат"), default=dict, blank=True)
    status = models.CharField(
        _("стан"),
        max_length=10,
        choices=Status.choices,
        default=Status.WAITING,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="import_batches",
        verbose_name=_("користувач"),
    )
    created_at = models.DateTimeField(_("створено"), auto_now_add=True)
    finished_at = models.DateTimeField(_("оброблено"), null=True, blank=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = _("пакет імпорту")
        verbose_name_plural = _("пакети імпорту")

    def __str__(self) -> str:
        """Джерело і номер."""
        return f"{self.source}: {self.batch_id}"

    def get_absolute_url(self) -> str:
        """Сторінка пакета."""
        return reverse("imports:batch_detail", kwargs={"pk": self.pk})


class RowError(models.Model):
    """Помилка рядка."""

    batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.CASCADE,
        related_name="errors",
        verbose_name=_("пакет імпорту"),
    )
    section = models.CharField(_("розділ"), max_length=20)
    row = models.PositiveIntegerField(_("рядок"))
    field = models.CharField(_("поле"), max_length=50)
    message = models.CharField(_("причина"), max_length=300)

    class Meta:
        ordering = ["id"]
        verbose_name = _("помилка рядка")
        verbose_name_plural = _("помилки рядків")

    def __str__(self) -> str:
        """Місце помилки."""
        return f"{self.section}[{self.row}].{self.field}: {self.message}"
