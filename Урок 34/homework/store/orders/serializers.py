from rest_framework import serializers

from .models import Order, OrderItem


class PickupItemSerializer(serializers.ModelSerializer):
    """Рядок замовлення."""

    name = serializers.CharField(source="product.name")
    unit = serializers.CharField(source="product.unit")
    cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, source="get_cost"
    )

    class Meta:
        model = OrderItem
        fields = ["id", "name", "unit", "quantity", "cost"]


class PickupOrderSerializer(serializers.ModelSerializer):
    """Замовлення для каси."""

    items = PickupItemSerializer(many=True)
    total = serializers.DecimalField(
        max_digits=12, decimal_places=2, source="get_total_cost"
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "first_name",
            "last_name",
            "created_at",
            "payment",
            "paid",
            "problem",
            "issued_at",
            "total",
            "items",
        ]
