from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.storage import StaticFilesStorage
from django.core.management import call_command
from django.urls import reverse

from shop.images import PRODUCT_IMAGES
from shop.models import Product
from shop.tests.factories import ProductFactory

COVER = "https://covers.openlibrary.org/b/id/1-L.jpg"


@pytest.mark.django_db
class TestCovers:
    """Обкладинки."""

    def test_cover_in_catalog(self, client) -> None:
        """Каталог."""
        ProductFactory(image_url=COVER)
        response = client.get(reverse("shop:product_list"))
        assert f'src="{COVER}"' in response.content.decode()

    def test_cover_on_detail(self, client) -> None:
        """Сторінка товару."""
        product = ProductFactory(image_url=COVER)
        response = client.get(
            reverse("shop:product_detail", args=[product.pk])
        )
        assert f'src="{COVER}"' in response.content.decode()

    def test_placeholder_without_cover(self, client, product: Product) -> None:
        """Заглушка."""
        response = client.get(
            reverse("shop:product_detail", args=[product.pk])
        )
        content = response.content.decode()
        assert f'alt="{product.name}"' not in content
        assert "bi-box-seam" in content

    def test_seed_sets_covers(self) -> None:
        """Сид."""
        call_command("seed_shop", stdout=StringIO())
        product = Product.objects.get(name="Смерть на Нілі")
        assert product.image_url == PRODUCT_IMAGES["Смерть на Нілі"]

    def test_seed_only_users(self, settings) -> None:
        """Без товарів."""
        settings.SEED_PASSWORD = "strong-pass-1"
        call_command("seed_shop", "--users", stdout=StringIO())
        assert not Product.objects.exists()
        cashier = get_user_model().objects.get(username="cashier")
        assert cashier.check_password("strong-pass-1")
        assert cashier.has_perm("sales.add_sale")

    def test_static_cover(self, client) -> None:
        """Обкладинка зі статики."""
        product = ProductFactory(image_url="img/products/kobzar.jpg")
        assert product.image_src == "/static/img/products/kobzar.jpg"
        response = client.get(
            reverse("shop:product_detail", args=[product.pk])
        )
        assert (
            'src="/static/img/products/kobzar.jpg"'
            in response.content.decode()
        )

    def test_missing_static_cover(self, monkeypatch) -> None:
        """Немає файлу."""

        def fail(self, name: str) -> str:
            raise ValueError(name)

        monkeypatch.setattr(StaticFilesStorage, "url", fail)
        product = ProductFactory(image_url="img/products/nope.jpg")
        assert product.image_src == ""

    def test_api_image_src(self, client) -> None:
        """API."""
        product = ProductFactory(image_url="img/products/kobzar.jpg")
        response = client.get(f"/api/products/{product.pk}/")
        assert (
            response.json()["image_src"] == "/static/img/products/kobzar.jpg"
        )
