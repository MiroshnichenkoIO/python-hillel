import json
from base64 import b64encode, encodebytes
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from imports.images import MAX_IMAGE_SIZE
from imports.models import ImportBatch, RowError
from imports.tasks import process_waiting
from sales.models import Sale
from sales.services import create_sale, refund_sale
from shop.caching import get_product
from shop.models import (
    Barcode,
    Category,
    Price,
    PriceType,
    Product,
    Stock,
    Warehouse,
)
from shop.services import get_online_warehouse, set_online_warehouse
from shop.tests.factories import ProductFactory, UserFactory, get_stock

URL = "/api/import/"
EXPORT_URL = "/api/export/sales/"
MODELS = [Category, PriceType, Warehouse, Product, Barcode, Price, Stock]


def send(api, data: dict) -> ImportBatch:
    """Надіслати пакет."""
    response = api.post(URL, data, format="json")
    assert response.status_code == 202, response.data
    return ImportBatch.objects.get(batch_id=data["batch_id"])


def get_item(external_id: str) -> Product:
    """Товар джерела."""
    return Product.objects.with_prices().get(external_id=external_id)


def sell(product: Product, quantity: int, code: str | None = None) -> Sale:
    """Продати."""
    warehouse = get_online_warehouse()
    if code:
        warehouse = Warehouse.objects.get(external_id=code)
    line = {"product": product, "price": product.price, "quantity": quantity}
    payment = {"method": "cash", "amount": product.price * quantity}
    sale, _ = create_sale(
        uuid4(), [line], [payment], channel="pos", warehouse=warehouse
    )
    return sale


def refund(sale: Sale, quantity: int) -> Sale:
    """Повернути."""
    line = {"line": sale.lines.get().pk, "quantity": quantity}
    data = {"key": uuid4(), "method": "cash", "lines": [line]}
    return refund_sale(sale, data, UserFactory())[0]


@pytest.fixture
def loaded(api, make_data) -> Product:
    """Завантажений товар."""
    send(api, make_data())
    set_online_warehouse(Warehouse.objects.get(external_id="w1"))
    return get_item("p1")


@pytest.mark.django_db
class TestImport:
    """Завантаження."""

    def test_creates_catalog(self, loaded: Product) -> None:
        """Каталог створено."""
        assert loaded.price == Decimal("250.00")
        assert loaded.stock == Decimal("12")
        assert loaded.category.parent.name == "Спорядження"
        assert loaded.barcodes.get().code == "2100000000012"

    def test_same_batch_twice(self, api, make_data) -> None:
        """Той самий пакет."""
        data = make_data()
        send(api, data)
        counts = [model.objects.count() for model in MODELS]
        response = api.post(URL, data, format="json")
        assert response.status_code == 200
        assert response.data["status"] == "done"
        assert [model.objects.count() for model in MODELS] == counts

    def test_same_data_in_new_batch(self, api, make_data) -> None:
        """Ті самі дані."""
        send(api, make_data())
        counts = [model.objects.count() for model in MODELS]
        pk = get_item("p1").pk
        batch = send(api, make_data())
        assert batch.status == ImportBatch.Status.DONE
        assert [model.objects.count() for model in MODELS] == counts
        assert get_item("p1").pk == pk

    def test_two_sources(self, api, make_data) -> None:
        """Два джерела."""
        send(api, make_data())
        data = make_data(source="other")
        data["products"][0]["barcodes"] = []
        data["products"][1]["barcodes"] = []
        send(api, data)
        assert Product.objects.filter(external_id="p1").count() == 2

    def test_bad_row_does_not_stop(self, api, make_data) -> None:
        """Рядок з помилкою."""
        data = make_data()
        data["products"][0]["vat_rate"] = "99"
        data["prices"][1]["price"] = "-5"
        data["stocks"].append("не рядок")
        batch = send(api, data)
        assert batch.status == ImportBatch.Status.DONE
        assert list(Product.objects.values_list("external_id", flat=True)) == [
            "p2"
        ]
        errors = set(batch.errors.values_list("section", "row", "field"))
        assert errors == {
            ("products", 1, "vat_rate"),
            ("prices", 2, "price"),
            ("prices", 1, "product_id"),
            ("stocks", 1, "product_id"),
            ("stocks", 3, "non_field_errors"),
        }

    def test_duplicate_rows(self, api, make_data) -> None:
        """Дубль у файлі."""
        data = make_data()
        data["products"].append({**data["products"][0], "name": "Новий"})
        data["prices"].append({**data["prices"][0], "price": "300"})
        batch = send(api, data)
        assert batch.status == ImportBatch.Status.DONE
        assert get_item("p1").name == "Новий"
        assert Price.objects.get(product__external_id="p1").price == 300

    def test_busy_barcode(self, api, make_data) -> None:
        """Зайнятий штрихкод."""
        Barcode.objects.create(product=ProductFactory(), code="2100000000012")
        batch = send(api, make_data())
        assert batch.errors.get().field == "barcodes"
        assert not get_item("p1").barcodes.exists()

    def test_barcode_moves(self, api, make_data, loaded: Product) -> None:
        """Штрихкод перейшов."""
        data = make_data()
        data["products"][0]["barcodes"] = ["2100000000029"]
        data["products"][1]["barcodes"] = ["2100000000012"]
        batch = send(api, data)
        assert not batch.errors.exists()
        assert loaded.barcodes.get().code == "2100000000029"

    def test_bad_barcode_message(self, api, make_data) -> None:
        """Довгий штрихкод."""
        data = make_data()
        data["products"][0]["barcodes"] = ["1" * 51]
        batch = send(api, data)
        assert "50" in batch.errors.filter(section="products").get().message

    def test_unknown_parent(self, api, make_data) -> None:
        """Немає батька."""
        data = make_data()
        data["categories"][0]["parent_id"] = "c9"
        batch = send(api, data)
        assert batch.errors.get().field == "parent_id"
        assert Category.objects.get(external_id="c2").parent is None

    def test_failed_batch_changes_nothing(self, api, make_data) -> None:
        """Збій."""
        data = make_data()
        with patch("imports.services.save_stocks", side_effect=RuntimeError):
            batch = send(api, data)
        assert batch.status == ImportBatch.Status.FAILED
        assert batch.payload["products"]
        assert not Product.objects.exists()

    def test_clears_cache(self, api, make_data, loaded: Product) -> None:
        """Кеш товару."""
        assert get_product(loaded.pk).price == Decimal("250.00")
        data = make_data()
        data["prices"][0]["price"] = "199.50"
        send(api, data)
        assert get_product(loaded.pk).price == Decimal("199.50")


def make_photo(image_format: str = "PNG") -> str:
    """Фото в Base64."""
    file = BytesIO()
    Image.new("RGB", (10, 10), "olive").save(file, image_format)
    return encodebytes(file.getvalue()).decode()


@pytest.mark.django_db
class TestImage:
    """Фото товару."""

    def send_image(self, api, make_data, **fields) -> ImportBatch:
        """Пакет з фото."""
        data = make_data()
        data["products"][0].update(fields)
        return send(api, data)

    def test_saves_file(self, api, make_data) -> None:
        """Файл збережено."""
        self.send_image(api, make_data, image=make_photo())
        product = get_item("p1")
        assert product.image.name.startswith("products/")
        assert product.image.name.endswith(".png")
        assert product.image_src == product.image.url
        assert Image.open(product.image).size == (10, 10)

    def test_same_photo_once(self, api, make_data, settings) -> None:
        """Без копій."""
        self.send_image(api, make_data, image=make_photo())
        self.send_image(api, make_data, image=make_photo())
        files = list((settings.MEDIA_ROOT / "products").iterdir())
        assert len(files) == 1

    def test_without_field_keeps(self, api, make_data) -> None:
        """Без поля фото лишається."""
        self.send_image(api, make_data, image=make_photo())
        send(api, make_data())
        assert get_item("p1").image

    @pytest.mark.parametrize("empty", ["", None])
    def test_empty_removes(self, api, make_data, empty) -> None:
        """Порожнє прибирає."""
        self.send_image(api, make_data, image=make_photo())
        self.send_image(api, make_data, image=empty)
        assert get_item("p1").image_src == ""

    @pytest.mark.parametrize(
        "image",
        ["не фото", "abc", "aGVsbG8=", make_photo("GIF")],
    )
    def test_bad_image(self, api, make_data, image) -> None:
        """Погане фото."""
        batch = self.send_image(api, make_data, image=image)
        assert batch.status == ImportBatch.Status.DONE
        assert batch.errors.filter(field="image", row=1).exists()
        assert get_item("p1").prices.get().price == Decimal("250.00")
        assert get_item("p1").image_src == ""

    def test_too_big(self, api, make_data) -> None:
        """Завелике фото."""
        image = b64encode(b"0" * (MAX_IMAGE_SIZE + 1)).decode()
        batch = self.send_image(api, make_data, image=image)
        assert "1 МБ" in batch.errors.get(field="image").message


@pytest.mark.django_db
class TestFullMode:
    """Повний набір."""

    def test_hides_missing(self, api, make_data, loaded: Product) -> None:
        """Зайве зникає."""
        own = ProductFactory(stock=3)
        data = make_data(mode="full")
        data["products"].pop(0)
        data["stocks"].pop(0)
        send(api, data)
        product = get_item("p1")
        assert not product.active
        assert product.stock == 0
        assert get_item("p2").active
        own.refresh_from_db()
        assert own.active
        assert get_stock(own) == 3

    def test_bad_row_is_not_missing(
        self, api, make_data, loaded: Product
    ) -> None:
        """Помилка не ховає товар."""
        data = make_data(mode="full")
        data["products"][0]["vat_rate"] = "99"
        data["stocks"][0]["quantity"] = "багато"
        send(api, data)
        assert get_item("p1").active
        assert get_item("p1").stock == 12

    def test_empty_full(self, api, make_data) -> None:
        """Порожній набір."""
        data = make_data(mode="full", products=[])
        response = api.post(URL, data, format="json")
        assert response.status_code == 400

    def test_delta_keeps_missing(
        self, api, make_data, loaded: Product
    ) -> None:
        """Зміни не ховають."""
        send(api, make_data(products=[], stocks=[]))
        assert get_item("p1").active
        assert get_item("p1").stock == 12


@pytest.mark.django_db
class TestStock:
    """Залишок і продажі."""

    def test_subtracts_new_sales(
        self, api, make_data, loaded: Product
    ) -> None:
        """Невраховані продажі."""
        first = sell(loaded, 3)
        sell(loaded, 2)
        send(api, make_data(sales_received_to=first.id))
        assert get_stock(loaded) == 10

    def test_all_sales_received(self, api, make_data, loaded: Product) -> None:
        """Усе враховано."""
        sale = sell(loaded, 3)
        send(api, make_data(sales_received_to=sale.id))
        assert get_stock(loaded) == 12

    def test_new_refund(self, api, make_data, loaded: Product) -> None:
        """Невраховане повернення."""
        sale = sell(loaded, 3)
        refund(sale, 2)
        send(api, make_data(sales_received_to=sale.id))
        assert get_stock(loaded) == 14

    def test_every_warehouse(self, api, make_data, loaded: Product) -> None:
        """Кожен склад окремо."""
        data = make_data(sales_received_to=0)
        data["warehouses"].append({**data["warehouses"][0], "id": "w2"})
        data["stocks"].append({**data["stocks"][0], "warehouse_id": "w2"})
        send(api, data)
        sell(loaded, 5, "w2")
        send(api, {**data, "batch_id": str(uuid4())})
        stocks = loaded.stocks.order_by("warehouse__external_id")
        assert [stock.quantity for stock in stocks] == [12, 7]

    def test_not_negative(self, api, make_data, loaded: Product) -> None:
        """Не менше нуля."""
        sell(loaded, 10)
        data = make_data(sales_received_to=0)
        data["stocks"][0]["quantity"] = "4"
        send(api, data)
        assert get_stock(loaded) == 0


@pytest.mark.django_db
class TestExport:
    """Вивантаження продажів."""

    def test_export(self, api, loaded: Product) -> None:
        """Нові продажі."""
        own = sell(ProductFactory(), 1)
        first = sell(loaded, 3)
        second = sell(loaded, 2)
        back = refund(second, 1)
        Sale.objects.update(recorded_at=timezone.now() - timedelta(minutes=5))
        fresh = sell(loaded, 1)

        data = api.get(EXPORT_URL, {"source": "test-1c"}).data
        ids = [sale["id"] for sale in data["sales"]]
        assert ids == [first.id, second.id, back.id]
        assert own.id not in ids and fresh.id not in ids
        assert data["last_id"] == back.id
        assert data["sales"][0]["warehouse_id"] == "w1"
        assert data["sales"][2]["kind"] == "refund"
        assert data["sales"][2]["original_id"] == second.id
        assert data["sales"][0]["lines"] == [
            {"product_id": "p1", "quantity": "3.000", "price": "250.00"}
        ]

        query = {"source": "test-1c", "after": back.id}
        data = api.get(EXPORT_URL, query).data
        assert data == {"last_id": back.id, "sales": []}

    def test_offline_after_fresh(self, api, loaded: Product) -> None:
        """Офлайн після свіжого."""
        fresh = sell(loaded, 1)
        offline = sell(loaded, 1)
        Sale.objects.filter(pk=offline.pk).update(
            created_at=timezone.now() - timedelta(hours=1)
        )
        data = api.get(EXPORT_URL, {"source": "test-1c"}).data
        assert data["sales"] == []

        Sale.objects.update(recorded_at=timezone.now() - timedelta(minutes=5))
        data = api.get(EXPORT_URL, {"source": "test-1c"}).data
        assert [sale["id"] for sale in data["sales"]] == [fresh.id, offline.id]

    def test_source_required(self, api) -> None:
        """Без джерела."""
        assert api.get(EXPORT_URL).status_code == 400


@pytest.mark.django_db
class TestAccess:
    """Права."""

    @pytest.mark.parametrize("url", [URL, EXPORT_URL])
    def test_without_permission(self, api, url: str) -> None:
        """Без права."""
        api.force_authenticate(UserFactory())
        assert api.get(url).status_code == 403
        api.force_authenticate(None)
        assert api.get(url).status_code == 401

    def test_status(self, api, make_data) -> None:
        """Стан пакета."""
        data = make_data()
        data["prices"][0]["price"] = "0"
        send(api, data)
        response = api.get(f"{URL}{data['batch_id']}/")
        assert response.data["result"]["products"] == 2
        assert response.data["errors_count"] == 1
        assert response.data["errors"][0]["row"] == 1
        assert api.get(URL).data["count"] == 1
        assert api.get(f"{URL}{uuid4()}/").status_code == 404


@pytest.mark.django_db
def test_process_waiting(importer, make_data) -> None:
    """Забутий пакет."""
    data = make_data()
    sections = {key: data[key] for key in data if isinstance(data[key], list)}
    ImportBatch.objects.create(
        batch_id=data["batch_id"], source="test-1c", payload=sections
    )
    assert process_waiting() == ["test-1c"]
    assert ImportBatch.objects.get().status == ImportBatch.Status.DONE
    assert process_waiting() == []


@pytest.mark.django_db
class TestPages:
    """Сторінки імпорту."""

    def upload(self, client, content: bytes):
        """Надіслати файл."""
        file = SimpleUploadedFile("data.json", content)
        url = reverse("imports:upload")
        return client.post(url, {"file": file}, follow=True)

    def test_upload(self, client, importer, make_data) -> None:
        """Файл з BOM."""
        client.force_login(importer)
        data = make_data()
        data["prices"][0]["price"] = "0"
        content = json.dumps(data).encode("utf-8-sig")
        page = self.upload(client, content).content.decode()
        assert "Файл прийнято" in page
        assert "prices" in page
        page = self.upload(client, content).content.decode()
        assert "Цей пакет уже завантажували" in page
        page = client.get(reverse("imports:batch_list")).content.decode()
        assert "test-1c" in page

    @pytest.mark.parametrize(
        "content, message",
        [
            (b"not json", "Це не JSON"),
            (b"\xff\xfe\xfa", "Це не JSON"),
            (b"{}", "batch_id"),
            (b"[1]", "non_field_errors"),
        ],
    )
    def test_bad_file(
        self, client, importer, content: bytes, message: str
    ) -> None:
        """Поганий файл."""
        client.force_login(importer)
        page = self.upload(client, content).content.decode()
        assert message in page
        assert not ImportBatch.objects.exists()

    def test_access(self, client) -> None:
        """Без права."""
        url = reverse("imports:batch_list")
        assert client.get(url).status_code == 302
        client.force_login(UserFactory())
        assert client.get(url).status_code == 403


@pytest.mark.django_db
def test_demo_file(api) -> None:
    """Демо-файл."""
    path = Path(settings.BASE_DIR).parent / "demo" / "products.json"
    if not path.exists():
        pytest.skip("demo")
    batch = send(api, json.loads(path.read_text(encoding="utf-8")))
    assert batch.result["products"] == 50
    assert not RowError.objects.exists()


@pytest.mark.django_db
def test_make_online_action(admin_client, loaded: Product) -> None:
    """Вибір складу сайту."""
    other = Warehouse.objects.create(
        code="2", name="Львів", price_type=PriceType.objects.first()
    )
    url = reverse("admin:shop_warehouse_changelist")
    data = {"action": "make_online", "_selected_action": [other.pk]}
    admin_client.post(url, data)
    assert Warehouse.objects.get(is_online=True) == other
    data["_selected_action"] = [other.pk, loaded.stocks.get().warehouse_id]
    admin_client.post(url, data)
    assert Warehouse.objects.get(is_online=True) == other
