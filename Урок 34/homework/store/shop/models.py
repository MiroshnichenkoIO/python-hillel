from decimal import Decimal
from uuid import uuid4

from django.db import models
from django.db.models.functions import Coalesce
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


def make_slug() -> str:
    """Новий слаг."""
    return f"category-{uuid4().hex[:12]}"


class ExternalModel(models.Model):
    """Об'єкт з облікової системи."""

    source = models.CharField(_("джерело"), max_length=50, blank=True)
    external_id = models.CharField(
        _("id у джерелі"), max_length=100, null=True, blank=True
    )

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                name="unique_external_%(class)s",
            ),
        ]


class Category(ExternalModel):
    """Категорія."""

    name = models.CharField(_("назва"), max_length=200)
    slug = models.SlugField(_("слаг"), unique=True, default=make_slug)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("батьківська категорія"),
    )

    class Meta(ExternalModel.Meta):
        verbose_name = _("категорія")
        verbose_name_plural = _("категорії")

    def __str__(self) -> str:
        """Назва."""
        return self.name


class PriceType(ExternalModel):
    """Тип цін."""

    name = models.CharField(_("назва"), max_length=100)
    currency = models.CharField(_("валюта"), max_length=3, default="UAH")
    vat_included = models.BooleanField(_("ціна з ПДВ"), default=True)

    class Meta(ExternalModel.Meta):
        verbose_name = _("тип цін")
        verbose_name_plural = _("типи цін")

    def __str__(self) -> str:
        """Назва."""
        return self.name


class WarehouseQuerySet(models.QuerySet):
    """Запити складів."""

    def pickup(self) -> "WarehouseQuerySet":
        """Магазини самовивозу."""
        return self.exclude(city="").order_by("name")


class Warehouse(ExternalModel):
    """Склад."""

    code = models.CharField(_("код"), max_length=20)
    name = models.CharField(_("назва"), max_length=100)
    city = models.CharField(_("місто"), max_length=100, blank=True)
    price_type = models.ForeignKey(
        PriceType,
        on_delete=models.PROTECT,
        related_name="warehouses",
        verbose_name=_("тип цін"),
    )
    is_online = models.BooleanField(_("склад сайту"), default=False)

    objects = WarehouseQuerySet.as_manager()

    class Meta(ExternalModel.Meta):
        verbose_name = _("склад")
        verbose_name_plural = _("склади")
        constraints = [
            *ExternalModel.Meta.constraints,
            models.UniqueConstraint(
                fields=["is_online"],
                condition=models.Q(is_online=True),
                name="one_online_warehouse",
            ),
        ]

    def __str__(self) -> str:
        """Назва."""
        return self.name


class ProductQuerySet(models.QuerySet):
    """Запити товарів."""

    def add_prices(
        self, warehouses: models.QuerySet[Warehouse]
    ) -> "ProductQuerySet":
        """Ціна і залишок складу."""
        price = Price.objects.filter(
            product=models.OuterRef("pk"),
            price_type__in=warehouses.values("price_type"),
        )
        stock = Stock.objects.filter(
            product=models.OuterRef("pk"), warehouse__in=warehouses
        )
        return self.annotate(
            price=models.Subquery(price.values("price")[:1]),
            stock=Coalesce(
                models.Subquery(stock.values("quantity")[:1]),
                Decimal("0"),
                output_field=models.DecimalField(
                    max_digits=12, decimal_places=3
                ),
            ),
        )

    def with_prices(self) -> "ProductQuerySet":
        """Ціна і залишок сайту."""
        return self.add_prices(Warehouse.objects.filter(is_online=True))

    def for_warehouse(self, warehouse: Warehouse) -> "ProductQuerySet":
        """Товари каси."""
        warehouses = Warehouse.objects.filter(pk=warehouse.pk)
        return self.add_prices(warehouses).filter(
            active=True, price__isnull=False
        )

    def online(self) -> "ProductQuerySet":
        """Товари сайту."""
        return self.with_prices().filter(active=True, price__isnull=False)


class Product(ExternalModel):
    """Товар."""

    class VatRate(models.TextChoices):
        """Ставка ПДВ."""

        VAT_20 = "20", "20 %"
        VAT_14 = "14", "14 %"
        VAT_7 = "7", "7 %"
        VAT_0 = "0", "0 %"
        NO_VAT = "none", _("без ПДВ")

    code = models.CharField(_("код"), max_length=50, blank=True)
    sku = models.CharField(_("артикул"), max_length=100, blank=True)
    name = models.CharField(_("назва"), max_length=200)
    brand = models.CharField(_("бренд / автор"), max_length=100, blank=True)
    description = models.TextField(_("опис"), blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="products",
        verbose_name=_("категорія"),
    )
    unit = models.CharField(_("одиниця"), max_length=20, default="шт")
    vat_rate = models.CharField(
        _("ставка ПДВ"),
        max_length=4,
        choices=VatRate.choices,
        default=VatRate.VAT_20,
    )
    uktzed = models.CharField(_("код УКТЗЕД"), max_length=20, blank=True)
    is_weight = models.BooleanField(_("ваговий"), default=False)
    is_service = models.BooleanField(_("послуга"), default=False)
    image = models.ImageField(_("фото"), upload_to="products", blank=True)
    image_url = models.CharField(
        _("посилання на фото"), max_length=300, blank=True
    )
    active = models.BooleanField(_("продається"), default=True)
    created_at = models.DateTimeField(_("створено"), auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta(ExternalModel.Meta):
        verbose_name = _("товар")
        verbose_name_plural = _("товари")

    def __str__(self) -> str:
        """Назва."""
        return self.name

    @property
    def image_src(self) -> str:
        """Адреса зображення."""
        if self.image:
            return self.image.url
        if not self.image_url or "://" in self.image_url:
            return self.image_url
        try:
            return static(self.image_url)
        except ValueError:
            return ""

    def get_absolute_url(self) -> str:
        """Сторінка товару."""
        return reverse("shop:product_detail", kwargs={"pk": self.pk})


class Barcode(models.Model):
    """Штрихкод."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="barcodes",
        verbose_name=_("товар"),
    )
    code = models.CharField(_("штрихкод"), max_length=50, unique=True)

    class Meta:
        verbose_name = _("штрихкод")
        verbose_name_plural = _("штрихкоди")

    def __str__(self) -> str:
        """Код."""
        return self.code


class Price(models.Model):
    """Ціна."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="prices",
        verbose_name=_("товар"),
    )
    price_type = models.ForeignKey(
        PriceType,
        on_delete=models.CASCADE,
        related_name="prices",
        verbose_name=_("тип цін"),
    )
    price = models.DecimalField(_("ціна"), max_digits=10, decimal_places=2)
    old_price = models.DecimalField(
        _("стара ціна"),
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = _("ціна")
        verbose_name_plural = _("ціни")
        constraints = [
            models.UniqueConstraint(
                fields=["product", "price_type"], name="unique_price"
            ),
        ]

    def __str__(self) -> str:
        """Ціна."""
        return f"{self.product}: {self.price}"


class Stock(models.Model):
    """Залишок."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="stocks",
        verbose_name=_("товар"),
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="stocks",
        verbose_name=_("склад"),
    )
    quantity = models.DecimalField(
        _("кількість"), max_digits=12, decimal_places=3, default=0
    )

    class Meta:
        verbose_name = _("залишок")
        verbose_name_plural = _("залишки")
        constraints = [
            models.UniqueConstraint(
                fields=["product", "warehouse"], name="unique_stock"
            ),
        ]

    def __str__(self) -> str:
        """Залишок."""
        return f"{self.product}: {self.quantity}"
