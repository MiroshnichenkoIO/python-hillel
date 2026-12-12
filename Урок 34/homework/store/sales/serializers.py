from decimal import Decimal

from rest_framework import serializers

from shop.models import Product, Warehouse

from .models import Sale, SaleLine, SalePayment

POS_METHODS = [SalePayment.Method.CASH, SalePayment.Method.CARD]
MIN_QUANTITY = Decimal("0.001")


class WarehouseSerializer(serializers.ModelSerializer):
    """Магазин."""

    class Meta:
        model = Warehouse
        fields = ["id", "name", "city"]


class CashierSerializer(serializers.Serializer):
    """Касир і магазини."""

    username = serializers.CharField()
    can_refund = serializers.BooleanField()
    warehouses = WarehouseSerializer(many=True)


class WarehouseQuerySerializer(serializers.Serializer):
    """Обраний магазин."""

    warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.all()
    )


class CashOperationSerializer(WarehouseQuerySerializer):
    """Внесення або вилучення."""

    key = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=["in", "out"])
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
    comment = serializers.CharField(
        max_length=200, allow_blank=True, default=""
    )


class ProductQuerySerializer(WarehouseQuerySerializer):
    """Пошук товару."""

    search = serializers.CharField(required=False, allow_blank=True)
    barcode = serializers.CharField(required=False)
    all = serializers.BooleanField(default=False)


class PosProductSerializer(serializers.ModelSerializer):
    """Товар каси."""

    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    stock = serializers.DecimalField(max_digits=12, decimal_places=3)
    image_src = serializers.CharField()
    barcodes = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field="code"
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "code",
            "barcodes",
            "name",
            "unit",
            "price",
            "stock",
            "is_weight",
            "is_service",
            "image_src",
        ]


class LineCreateSerializer(serializers.Serializer):
    """Новий рядок."""

    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all()
    )
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=MIN_QUANTITY
    )
    price = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False
    )

    def validate(self, attrs: dict) -> dict:
        """Ціла кількість."""
        if not attrs["product"].is_weight and attrs["quantity"] % 1:
            raise serializers.ValidationError(
                {"quantity": "Quantity must be a whole number"}
            )
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    """Оплата."""

    method = serializers.ChoiceField(choices=POS_METHODS)
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )

    class Meta:
        model = SalePayment
        fields = ["method", "amount"]


class OrderPaySerializer(serializers.Serializer):
    """Оплата замовлення."""

    key = serializers.UUIDField()
    payments = PaymentSerializer(many=True, allow_empty=False)


class SaleCreateSerializer(OrderPaySerializer):
    """Новий продаж."""

    warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.all()
    )
    lines = LineCreateSerializer(many=True, allow_empty=False)
    offline = serializers.BooleanField(default=False)
    sold_at = serializers.DateTimeField(required=False)

    def validate(self, attrs: dict) -> dict:
        """Ціни каси."""
        no_price = any("price" not in line for line in attrs["lines"])
        if attrs["offline"] and no_price:
            raise serializers.ValidationError(
                {"lines": "Price is required offline"}
            )
        return attrs


class RefundLineSerializer(serializers.Serializer):
    """Рядок повернення."""

    line = serializers.PrimaryKeyRelatedField(
        queryset=SaleLine.objects.select_related("product")
    )
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=MIN_QUANTITY
    )

    def validate(self, attrs: dict) -> dict:
        """Ціла кількість."""
        product = attrs["line"].product
        if not product.is_weight and attrs["quantity"] % 1:
            raise serializers.ValidationError(
                {"quantity": "Quantity must be a whole number"}
            )
        return {**attrs, "line": attrs["line"].pk}


class RefundCreateSerializer(serializers.Serializer):
    """Нове повернення."""

    key = serializers.UUIDField()
    method = serializers.ChoiceField(choices=POS_METHODS)
    lines = RefundLineSerializer(many=True, allow_empty=False)

    def validate_lines(self, lines: list[dict]) -> list[dict]:
        """Без повторів."""
        if len({line["line"] for line in lines}) < len(lines):
            raise serializers.ValidationError("Lines must be unique")
        return lines


class SaleLineSerializer(serializers.ModelSerializer):
    """Рядок чека."""

    name = serializers.CharField(source="product.name")
    unit = serializers.CharField(source="product.unit")
    is_weight = serializers.BooleanField(source="product.is_weight")
    cost = serializers.DecimalField(max_digits=12, decimal_places=2)
    left = serializers.DecimalField(max_digits=12, decimal_places=3)

    class Meta:
        model = SaleLine
        fields = [
            "id",
            "name",
            "unit",
            "is_weight",
            "price",
            "quantity",
            "cost",
            "left",
        ]


class SalePaymentSerializer(serializers.ModelSerializer):
    """Оплата чека."""

    class Meta:
        model = SalePayment
        fields = ["method", "amount"]


class SaleSerializer(serializers.ModelSerializer):
    """Чек."""

    warehouse = serializers.CharField(source="warehouse.name")
    cashier = serializers.CharField(source="cashier.username")
    lines = SaleLineSerializer(many=True)
    payments = SalePaymentSerializer(many=True)

    class Meta:
        model = Sale
        fields = [
            "id",
            "kind",
            "original",
            "order",
            "warehouse",
            "cashier",
            "created_at",
            "total",
            "fiscal_status",
            "fiscal_number",
            "fiscal_url",
            "offline",
            "lines",
            "payments",
        ]


class ShiftTotalsSerializer(serializers.Serializer):
    """Підсумки зміни."""

    receipts = serializers.IntegerField()
    sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    refunds = serializers.DecimalField(max_digits=12, decimal_places=2)
    cash = serializers.DecimalField(max_digits=12, decimal_places=2)
    card = serializers.DecimalField(max_digits=12, decimal_places=2)
    cash_start = serializers.DecimalField(max_digits=12, decimal_places=2)
    cash_in = serializers.DecimalField(max_digits=12, decimal_places=2)
    cash_out = serializers.DecimalField(max_digits=12, decimal_places=2)
    cash_left = serializers.DecimalField(max_digits=12, decimal_places=2)


class ShiftSerializer(serializers.Serializer):
    """Зміна."""

    id = serializers.IntegerField()
    cashier = serializers.CharField()
    opened_at = serializers.DateTimeField()
    closed_at = serializers.DateTimeField(allow_null=True)
    totals = ShiftTotalsSerializer()


class RegisterSerializer(serializers.Serializer):
    """Каса."""

    shift = ShiftSerializer(allow_null=True)


class SummarySerializer(serializers.Serializer):
    """Підсумок дня."""

    cash = serializers.DecimalField(max_digits=12, decimal_places=2)
    card = serializers.DecimalField(max_digits=12, decimal_places=2)
