from decimal import Decimal

from rest_framework import serializers

from receipts.models import (
    CashOperation,
    CashRegister,
    Receipt,
    ReceiptLine,
    ReceiptPayment,
    Shift,
    get_cost,
)
from receipts.services import get_open_shift, get_totals


class ShiftSerializer(serializers.ModelSerializer):
    """Зміна."""

    totals = serializers.SerializerMethodField()

    class Meta:
        model = Shift
        fields = ["id", "cashier", "opened_at", "closed_at", "totals"]

    def get_totals(self, shift: Shift) -> dict[str, str]:
        """Підсумки."""
        return {name: str(value) for name, value in get_totals(shift).items()}


class RegisterSerializer(serializers.ModelSerializer):
    """Каса."""

    shift = serializers.SerializerMethodField()

    class Meta:
        model = CashRegister
        fields = ["code", "name", "shift"]

    def get_shift(self, register: CashRegister) -> dict | None:
        """Відкрита зміна."""
        shift = get_open_shift(register)
        return ShiftSerializer(shift).data if shift else None


class ShiftOpenSerializer(serializers.Serializer):
    """Хто відкриває."""

    cashier = serializers.CharField(max_length=150)


class CashOperationSerializer(serializers.Serializer):
    """Внесення або вилучення."""

    key = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=CashOperation.Kind.choices)
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
    cashier = serializers.CharField(max_length=150)
    comment = serializers.CharField(
        max_length=200, allow_blank=True, default=""
    )


class ReceiptLineSerializer(serializers.ModelSerializer):
    """Рядок."""

    class Meta:
        model = ReceiptLine
        fields = ["code", "name", "price", "quantity"]


class ReceiptPaymentSerializer(serializers.ModelSerializer):
    """Оплата."""

    class Meta:
        model = ReceiptPayment
        fields = ["method", "amount"]


class ReceiptCreateSerializer(serializers.Serializer):
    """Новий чек."""

    key = serializers.UUIDField()
    register = serializers.SlugRelatedField(
        slug_field="code", queryset=CashRegister.objects.all()
    )
    kind = serializers.ChoiceField(choices=Receipt.Kind.choices)
    original = serializers.SlugRelatedField(
        slug_field="key",
        queryset=Receipt.objects.filter(kind=Receipt.Kind.SALE),
        allow_null=True,
    )
    number = serializers.IntegerField(min_value=1)
    cashier = serializers.CharField(max_length=150, allow_blank=True)
    lines = ReceiptLineSerializer(many=True, allow_empty=False)
    payments = ReceiptPaymentSerializer(many=True, allow_empty=False)

    def validate(self, attrs: dict) -> dict:
        """Суми і первинний чек."""
        total = sum(
            get_cost(line["price"], line["quantity"])
            for line in attrs["lines"]
        )
        paid = sum(
            (payment["amount"] for payment in attrs["payments"]),
            Decimal("0"),
        )
        if total != paid:
            raise serializers.ValidationError(
                {"payments": "Payments must equal the total"}
            )
        is_refund = attrs["kind"] == Receipt.Kind.REFUND
        if is_refund != bool(attrs["original"]):
            raise serializers.ValidationError(
                {"original": "Only a refund has an original receipt"}
            )
        return attrs


class ReceiptSerializer(serializers.ModelSerializer):
    """Стан чека."""

    class Meta:
        model = Receipt
        fields = ["key", "status", "message", "fiscal_number", "url"]
