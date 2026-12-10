import pytest

from shop.models import Product

from .factories import ProductFactory

URL = "/"


@pytest.mark.django_db
class TestCategories:
    """Фільтр категорій."""

    def test_filter(self, client, product: Product) -> None:
        """Лише одна категорія."""
        other = ProductFactory()
        response = client.get(URL, {"category": product.category.slug})
        assert list(response.context["page_obj"]) == [product]
        assert product.category != other.category

    def test_counts(self, client, product: Product) -> None:
        """Кількість товарів."""
        ProductFactory(category=product.category)
        ProductFactory(active=False)
        categories = client.get(URL).context["categories"]
        assert [category.count for category in categories] == [2]

    def test_hero_only_first(self, client, product: Product) -> None:
        """Котик лише на головній."""
        assert "hero-cat" in client.get(URL).content.decode()
        content = client.get(URL, {"q": product.name}).content.decode()
        assert "hero-cat" not in content
