from decimal import Decimal

import factory
from django.contrib.auth import get_user_model

from shop.models import Category, Product
from shop.services import set_price, set_stock

User = get_user_model()


def get_stock(product: Product) -> Decimal:
    """Залишок."""
    return Product.objects.with_prices().get(pk=product.pk).stock


class UserFactory(factory.django.DjangoModelFactory):
    """Користувач."""

    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")


class CategoryFactory(factory.django.DjangoModelFactory):
    """Категорія."""

    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Категорія {n}")
    slug = factory.Sequence(lambda n: f"category-{n}")


class ProductFactory(factory.django.DjangoModelFactory):
    """Товар."""

    class Meta:
        model = Product

    name = factory.Sequence(lambda n: f"Товар {n}")
    brand = "Іван Франко"
    category = factory.SubFactory(CategoryFactory)

    @classmethod
    def _create(
        cls,
        model_class: type[Product],
        *args,
        price: Decimal = Decimal("100.00"),
        stock: Decimal = Decimal("5"),
        **kwargs,
    ) -> Product:
        """Товар з ціною і залишком."""
        product = super()._create(model_class, *args, **kwargs)
        set_price(product, price)
        set_stock(product, stock)
        return Product.objects.with_prices().get(pk=product.pk)
