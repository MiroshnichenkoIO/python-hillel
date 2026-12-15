from decimal import Decimal

from rest_framework import serializers

from cart.models import CartItem, CartModel
from orders.forms import check_delivery
from orders.models import Order, OrderItem
from shop.models import Category, Product, Warehouse
from shop.services import set_price, set_stock


class CategorySerializer(serializers.ModelSerializer):
    """Категорія."""

    products_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "products_count"]


class ProductShortSerializer(serializers.ModelSerializer):
    """Коротко про товар."""

    price = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = Product
        fields = ["id", "name", "brand", "price"]


class CategoryDetailSerializer(serializers.ModelSerializer):
    """Категорія з товарами."""

    products = ProductShortSerializer(many=True, read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "products"]


class ProductSerializer(serializers.ModelSerializer):
    """Товар."""

    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source="category", write_only=True
    )
    image_src = serializers.CharField(read_only=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    stock = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=0, required=False
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "code",
            "sku",
            "name",
            "brand",
            "price",
            "description",
            "stock",
            "unit",
            "vat_rate",
            "uktzed",
            "is_weight",
            "is_service",
            "active",
            "image_url",
            "image_src",
            "category",
            "category_id",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_price(self, value: Decimal) -> Decimal:
        """Ціна."""
        if value <= 0:
            raise serializers.ValidationError("Price must be positive")
        return value

    def create(self, validated_data: dict) -> Product:
        """Створити."""
        price = validated_data.pop("price")
        stock = validated_data.pop("stock", 0)
        product = super().create(validated_data)
        set_price(product, price)
        set_stock(product, stock)
        return Product.objects.with_prices().get(pk=product.pk)

    def update(self, instance: Product, validated_data: dict) -> Product:
        """Змінити."""
        price = validated_data.pop("price", None)
        stock = validated_data.pop("stock", None)
        product = super().update(instance, validated_data)
        if price is not None:
            set_price(product, price)
        if stock is not None:
            set_stock(product, stock)
        return Product.objects.with_prices().get(pk=product.pk)


class CartItemSerializer(serializers.ModelSerializer):
    """Рядок кошика."""

    product = ProductShortSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.online(), source="product", write_only=True
    )
    cost = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, source="get_cost"
    )

    class Meta:
        model = CartItem
        fields = ["id", "product", "product_id", "quantity", "cost"]

    def validate_quantity(self, value: int) -> int:
        """Кількість."""
        if value < 1:
            raise serializers.ValidationError("Quantity must be at least 1")
        return value

    def validate(self, attrs: dict) -> dict:
        """Залишок."""
        if self.instance is not None:
            attrs.pop("product", None)
        product = attrs.get("product") or self.instance.product
        quantity = attrs.get("quantity", 1)
        if quantity > product.stock:
            raise serializers.ValidationError(
                {"quantity": f"Only {int(product.stock)} in stock"}
            )
        return attrs

    def create(self, validated_data: dict) -> CartItem:
        """Додати або збільшити."""
        item, created = CartItem.objects.get_or_create(
            cart=validated_data["cart"],
            product=validated_data["product"],
            defaults={"quantity": validated_data.get("quantity", 1)},
        )
        if not created:
            item.quantity = min(
                item.quantity + validated_data.get("quantity", 1),
                int(validated_data["product"].stock),
            )
            item.save(update_fields=["quantity"])
        item.product = validated_data["product"]
        return item


class CartSerializer(serializers.ModelSerializer):
    """Кошик."""

    items = CartItemSerializer(many=True, read_only=True, source="get_items")
    total_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        read_only=True,
        source="get_total_price",
    )

    class Meta:
        model = CartModel
        fields = ["id", "items", "total_price", "created_at"]


class OrderItemSerializer(serializers.ModelSerializer):
    """Рядок замовлення."""

    product = ProductShortSerializer(read_only=True)
    cost = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, source="get_cost"
    )

    class Meta:
        model = OrderItem
        fields = ["id", "product", "price", "quantity", "cost"]


class OrderSerializer(serializers.ModelSerializer):
    """Замовлення."""

    items = OrderItemSerializer(many=True, read_only=True)
    user = serializers.ReadOnlyField(source="user.username")
    pickup = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.pickup(), required=False, allow_null=True
    )
    total_cost = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        read_only=True,
        source="get_total_cost",
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "user",
            "first_name",
            "last_name",
            "email",
            "pickup",
            "city",
            "address",
            "payment",
            "status",
            "paid",
            "issued_at",
            "problem",
            "created_at",
            "items",
            "total_cost",
        ]
        read_only_fields = [
            "id",
            "status",
            "paid",
            "issued_at",
            "problem",
            "created_at",
        ]

    def validate(self, attrs: dict) -> dict:
        """Адреса або магазин."""
        data = {
            name: attrs.get(name, getattr(self.instance, name, None))
            for name in ("pickup", "city", "address", "payment")
        }
        errors = check_delivery(data)
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
