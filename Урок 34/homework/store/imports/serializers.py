from decimal import Decimal

from rest_framework import serializers

from sales.models import Sale, SaleLine
from shop.models import Category, PriceType, Product, Warehouse

from .models import ImportBatch, RowError

SECTIONS = [
    "price_types",
    "warehouses",
    "categories",
    "products",
    "prices",
    "stocks",
]


class BatchSerializer(serializers.Serializer):
    """Вхідний пакет."""

    batch_id = serializers.UUIDField()
    source = serializers.SlugField(max_length=50)
    mode = serializers.ChoiceField(
        choices=ImportBatch.Mode.choices, default=ImportBatch.Mode.DELTA
    )
    generated_at = serializers.DateTimeField(required=False, allow_null=True)
    sales_received_to = serializers.IntegerField(
        min_value=0, required=False, allow_null=True
    )
    price_types = serializers.ListField(default=list)
    warehouses = serializers.ListField(default=list)
    categories = serializers.ListField(default=list)
    products = serializers.ListField(default=list)
    prices = serializers.ListField(default=list)
    stocks = serializers.ListField(default=list)

    def validate(self, attrs: dict) -> dict:
        """Повний набір не порожній."""
        if attrs["mode"] == ImportBatch.Mode.FULL and not attrs["products"]:
            raise serializers.ValidationError(
                {"products": "Full batch must contain products"}
            )
        return attrs


class PriceTypeRowSerializer(serializers.ModelSerializer):
    """Рядок типу цін."""

    id = serializers.CharField(source="external_id", max_length=100)

    class Meta:
        model = PriceType
        fields = ["id", "name", "currency", "vat_included"]


class WarehouseRowSerializer(serializers.ModelSerializer):
    """Рядок складу."""

    id = serializers.CharField(source="external_id", max_length=100)
    price_type_id = serializers.CharField()

    class Meta:
        model = Warehouse
        fields = ["id", "code", "name", "city", "price_type_id"]


class CategoryRowSerializer(serializers.ModelSerializer):
    """Рядок категорії."""

    id = serializers.CharField(source="external_id", max_length=100)
    parent_id = serializers.CharField(required=False, allow_null=True)

    class Meta:
        model = Category
        fields = ["id", "name", "parent_id"]


class ProductRowSerializer(serializers.ModelSerializer):
    """Рядок товару."""

    id = serializers.CharField(source="external_id", max_length=100)
    category_id = serializers.CharField()
    barcodes = serializers.ListField(
        child=serializers.CharField(max_length=50), required=False
    )
    image = serializers.CharField(
        required=False, allow_blank=True, allow_null=True
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "code",
            "sku",
            "name",
            "brand",
            "description",
            "category_id",
            "unit",
            "barcodes",
            "vat_rate",
            "uktzed",
            "is_weight",
            "is_service",
            "image",
            "image_url",
            "active",
        ]


class PriceRowSerializer(serializers.Serializer):
    """Рядок ціни."""

    product_id = serializers.CharField()
    price_type_id = serializers.CharField()
    price = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.01")
    )
    old_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True
    )


class StockRowSerializer(serializers.Serializer):
    """Рядок залишку."""

    product_id = serializers.CharField()
    warehouse_id = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3)


class RowErrorSerializer(serializers.ModelSerializer):
    """Помилка рядка."""

    class Meta:
        model = RowError
        fields = ["section", "row", "field", "message"]


class ImportBatchSerializer(serializers.ModelSerializer):
    """Стан пакета."""

    errors_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ImportBatch
        fields = [
            "batch_id",
            "source",
            "mode",
            "status",
            "result",
            "errors_count",
            "created_at",
            "finished_at",
        ]


class ImportBatchDetailSerializer(ImportBatchSerializer):
    """Пакет з помилками."""

    errors = RowErrorSerializer(many=True, read_only=True)

    class Meta(ImportBatchSerializer.Meta):
        fields = [*ImportBatchSerializer.Meta.fields, "errors"]


class ExportLineSerializer(serializers.ModelSerializer):
    """Рядок продажу."""

    product_id = serializers.CharField(source="product.external_id")

    class Meta:
        model = SaleLine
        fields = ["product_id", "quantity", "price"]


class ExportSaleSerializer(serializers.ModelSerializer):
    """Продаж."""

    warehouse_id = serializers.CharField(source="warehouse.external_id")
    original_id = serializers.IntegerField(allow_null=True)
    lines = ExportLineSerializer(many=True)

    class Meta:
        model = Sale
        fields = [
            "id",
            "kind",
            "channel",
            "original_id",
            "warehouse_id",
            "created_at",
            "lines",
        ]


class SalesQuerySerializer(serializers.Serializer):
    """Параметри вивантаження."""

    source = serializers.SlugField(max_length=50)
    after = serializers.IntegerField(min_value=0, default=0)


class SalesExportSerializer(serializers.Serializer):
    """Вивантаження продажів."""

    last_id = serializers.IntegerField()
    sales = ExportSaleSerializer(many=True)
