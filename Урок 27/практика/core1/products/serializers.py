from rest_framework import serializers
from .models import Product


class ProductSerializer(serializers.ModelSerializer):
    """Товар."""

    class Meta:
        model = Product
        fields = [
            "id", "name", "description", "price",
            "quantity", "is_available", "created_at",
        ]
        read_only_fields = ["id", "created_at"]
