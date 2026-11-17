from rest_framework import serializers
from .models import Book, Review, Category


class BookSerializer(serializers.ModelSerializer):
    final_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    owner = serializers.ReadOnlyField(source='owner.username')

    class Meta:
        model = Book
        fields = ["id", "title", "author", "description", "price", "discount", "final_price", "published_date", "owner", "created_at"]
        read_only_fields = ["id", "created_at", "discount"]


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "author_name", "text", "rating", "created_at"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class BookDetailSerializer(serializers.ModelSerializer):
    reviews = ReviewSerializer(many=True, read_only=True)
    category = CategorySerializer(read_only=True)
    category_name = serializers.CharField(write_only=True, required=False, allow_null=True)
    owner = serializers.ReadOnlyField(source='owner.username')

    class Meta:
        model = Book
        fields = ["id", "title", "author", "description", "price", "published_date", "category", "category_name", "owner", "reviews"]

    def validate_category_name(self, value):
        """Перевіряє, що категорія з такою назвою існує"""
        if value is None:
            return None
        try:
            return Category.objects.get(name=value)
        except Category.DoesNotExist:
            raise serializers.ValidationError(f"Category '{value}' does not exist")

    def create(self, validated_data):
        if 'category_name' in validated_data:
            validated_data['category'] = validated_data.pop('category_name')
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if 'category_name' in validated_data:
            validated_data['category'] = validated_data.pop('category_name')
        return super().update(instance, validated_data)
