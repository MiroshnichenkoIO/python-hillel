import logging

from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from rest_framework.serializers import Serializer

from sales.services import get_sold
from shop.caching import clear_pages_cache, clear_products_cache
from shop.models import (
    Barcode,
    Category,
    Price,
    PriceType,
    Product,
    Stock,
    Warehouse,
)

from .images import save_image
from .models import ImportBatch, RowError
from .serializers import (
    SECTIONS,
    CategoryRowSerializer,
    PriceRowSerializer,
    PriceTypeRowSerializer,
    ProductRowSerializer,
    StockRowSerializer,
    WarehouseRowSerializer,
)

logger = logging.getLogger("imports")

EXTERNAL_KEYS = ["source", "external_id"]
PRODUCT_FIELDS = [
    "code",
    "sku",
    "name",
    "brand",
    "description",
    "category_id",
    "unit",
    "vat_rate",
    "uktzed",
    "is_weight",
    "is_service",
    "image_url",
    "active",
]


def get_batches() -> QuerySet[ImportBatch]:
    """Журнал пакетів."""
    return (
        ImportBatch.objects.defer("payload")
        .annotate(errors_count=Count("errors"))
        .order_by("-id")
    )


def receive_batch(data: dict, user: AbstractUser) -> tuple[ImportBatch, bool]:
    """Прийняти пакет."""
    return ImportBatch.objects.get_or_create(
        batch_id=data["batch_id"],
        defaults={
            "source": data["source"],
            "mode": data["mode"],
            "generated_at": data.get("generated_at"),
            "sales_received_to": data.get("sales_received_to"),
            "payload": {section: data[section] for section in SECTIONS},
            "user": user,
        },
    )


def add_error(
    batch: ImportBatch, section: str, row: int, field: str, message: str
) -> None:
    """Записати помилку."""
    RowError.objects.create(
        batch=batch,
        section=section,
        row=row,
        field=field,
        message=message[:300],
    )


def first_message(messages: list | dict) -> str:
    """Перша причина."""
    while not isinstance(messages, str):
        if isinstance(messages, dict):
            messages = list(messages.values())
        messages = messages[0]
    return messages


def check_rows(
    batch: ImportBatch, section: str, serializer_class: type[Serializer]
) -> list[dict]:
    """Правильні рядки."""
    rows = []
    for number, data in enumerate(batch.payload[section], start=1):
        serializer = serializer_class(data=data)
        if serializer.is_valid():
            row = {"source": batch.source, "number": number}
            rows.append({**row, **serializer.validated_data})
            continue
        for field, messages in serializer.errors.items():
            add_error(batch, section, number, field, first_message(messages))
    return rows


def get_ids(
    model: type[models.Model], source: str, external_ids: set[str]
) -> dict[str, int]:
    """Наші id."""
    return dict(
        model.objects.filter(
            source=source, external_id__in=external_ids
        ).values_list("external_id", "pk")
    )


def link_rows(
    batch: ImportBatch,
    section: str,
    rows: list[dict],
    field: str,
    model: type[models.Model],
) -> list[dict]:
    """Замінити id джерела на наші."""
    ids = get_ids(model, batch.source, {row[field] for row in rows})
    linked = []
    for row in rows:
        if row[field] in ids:
            linked.append({**row, field: ids[row[field]]})
        else:
            message = f"Не знайдено: {row[field]}"
            add_error(batch, section, row["number"], field, message)
    return linked


def save_rows(
    model: type[models.Model],
    rows: list[dict],
    keys: list[str],
    fields: list[str],
) -> int:
    """Створити або оновити."""
    unique = {tuple(row[key] for key in keys): row for row in rows}
    items = [
        model(**{name: row[name] for name in keys + fields if name in row})
        for row in unique.values()
    ]
    model.objects.bulk_create(
        items,
        batch_size=1000,
        update_conflicts=True,
        unique_fields=keys,
        update_fields=fields,
    )
    return len(items)


def save_price_types(batch: ImportBatch) -> int:
    """Типи цін."""
    rows = check_rows(batch, "price_types", PriceTypeRowSerializer)
    fields = ["name", "currency", "vat_included"]
    return save_rows(PriceType, rows, EXTERNAL_KEYS, fields)


def save_warehouses(batch: ImportBatch) -> int:
    """Склади."""
    rows = check_rows(batch, "warehouses", WarehouseRowSerializer)
    rows = link_rows(batch, "warehouses", rows, "price_type_id", PriceType)
    fields = ["code", "name", "city", "price_type_id"]
    return save_rows(Warehouse, rows, EXTERNAL_KEYS, fields)


def save_categories(batch: ImportBatch) -> int:
    """Категорії."""
    rows = check_rows(batch, "categories", CategoryRowSerializer)
    count = save_rows(Category, rows, EXTERNAL_KEYS, ["name"])

    categories = Category.objects.filter(source=batch.source)
    roots = [row["external_id"] for row in rows if not row.get("parent_id")]
    categories.filter(external_id__in=roots).update(parent=None)

    children = [row for row in rows if row.get("parent_id")]
    children = link_rows(batch, "categories", children, "parent_id", Category)
    for row in children:
        categories.filter(external_id=row["external_id"]).update(
            parent=row["parent_id"]
        )
    return count


def save_barcodes(batch: ImportBatch, rows: list[dict]) -> None:
    """Штрихкоди."""
    rows = [row for row in rows if "barcodes" in row]
    ids = get_ids(Product, batch.source, {row["external_id"] for row in rows})
    Barcode.objects.filter(product_id__in=ids.values()).delete()

    codes = {code for row in rows for code in row["barcodes"]}
    busy = set(
        Barcode.objects.filter(code__in=codes).values_list("code", flat=True)
    )
    barcodes = []
    for row in rows:
        for code in dict.fromkeys(row["barcodes"]):
            if code in busy:
                message = f"Штрихкод уже має інший товар: {code}"
                add_error(
                    batch, "products", row["number"], "barcodes", message
                )
                continue
            busy.add(code)
            product_id = ids[row["external_id"]]
            barcodes.append(Barcode(product_id=product_id, code=code))
    Barcode.objects.bulk_create(barcodes, batch_size=1000)


def save_images(batch: ImportBatch, rows: list[dict]) -> None:
    """Фото."""
    for row in rows:
        if "image" not in row:
            continue
        try:
            name = save_image(row["image"]) if row["image"] else ""
        except ValueError as error:
            add_error(batch, "products", row["number"], "image", str(error))
            continue
        Product.objects.filter(
            source=batch.source, external_id=row["external_id"]
        ).update(image=name)


def get_sent(batch: ImportBatch, section: str, *fields: str) -> set[tuple]:
    """Ключі з файлу."""
    return {
        tuple(str(row.get(field)) for field in fields)
        for row in batch.payload[section]
        if isinstance(row, dict)
    }


def hide_missing_products(batch: ImportBatch) -> None:
    """Зняти з продажу."""
    sent = get_sent(batch, "products", "id")
    products = Product.objects.filter(source=batch.source, active=True)
    missing = [
        pk
        for pk, external_id in products.values_list("pk", "external_id")
        if (external_id,) not in sent
    ]
    Product.objects.filter(pk__in=missing).update(active=False)


def save_products(batch: ImportBatch) -> int:
    """Товари."""
    rows = check_rows(batch, "products", ProductRowSerializer)
    rows = link_rows(batch, "products", rows, "category_id", Category)
    rows = list({row["external_id"]: row for row in rows}.values())
    count = save_rows(Product, rows, EXTERNAL_KEYS, PRODUCT_FIELDS)
    save_barcodes(batch, rows)
    save_images(batch, rows)
    if batch.mode == ImportBatch.Mode.FULL:
        hide_missing_products(batch)
    return count


def save_prices(batch: ImportBatch) -> int:
    """Ціни."""
    rows = check_rows(batch, "prices", PriceRowSerializer)
    rows = link_rows(batch, "prices", rows, "product_id", Product)
    rows = link_rows(batch, "prices", rows, "price_type_id", PriceType)
    keys = ["product_id", "price_type_id"]
    return save_rows(Price, rows, keys, ["price", "old_price"])


def lock_stocks(batch: ImportBatch, product_ids: set[int]) -> None:
    """Заблокувати залишки."""
    stocks = Q(product_id__in=product_ids)
    if batch.mode == ImportBatch.Mode.FULL:
        stocks |= Q(
            warehouse__in=Warehouse.objects.filter(source=batch.source)
        )
    list(
        Stock.objects.select_for_update()
        .filter(stocks)
        .order_by("product_id", "warehouse_id")
    )


def clear_missing_stocks(batch: ImportBatch) -> None:
    """Обнулити залишки."""
    sent = get_sent(batch, "stocks", "product_id", "warehouse_id")
    stocks = Stock.objects.filter(
        product__source=batch.source, warehouse__source=batch.source
    ).values_list("pk", "product__external_id", "warehouse__external_id")
    missing = [pk for pk, *key in stocks if tuple(key) not in sent]
    Stock.objects.filter(pk__in=missing).update(quantity=0)


def save_stocks(batch: ImportBatch) -> int:
    """Залишки."""
    rows = check_rows(batch, "stocks", StockRowSerializer)
    rows = link_rows(batch, "stocks", rows, "product_id", Product)
    rows = link_rows(batch, "stocks", rows, "warehouse_id", Warehouse)
    product_ids = {row["product_id"] for row in rows}
    lock_stocks(batch, product_ids)

    sold = {}
    if batch.sales_received_to is not None:
        sold = get_sold(product_ids, batch.sales_received_to)
    for row in rows:
        key = (row["product_id"], row["warehouse_id"])
        row["quantity"] -= sold.get(key, 0)
        row["quantity"] = max(row["quantity"], 0)

    if batch.mode == ImportBatch.Mode.FULL and batch.payload["stocks"]:
        clear_missing_stocks(batch)
    keys = ["product_id", "warehouse_id"]
    return save_rows(Stock, rows, keys, ["quantity"])


def save_batch(batch: ImportBatch) -> dict[str, int]:
    """Записати пакет."""
    return {
        "price_types": save_price_types(batch),
        "warehouses": save_warehouses(batch),
        "categories": save_categories(batch),
        "products": save_products(batch),
        "prices": save_prices(batch),
        "stocks": save_stocks(batch),
    }


@transaction.atomic
def process_next(source: str) -> ImportBatch | None:
    """Обробити наступний пакет."""
    batch = (
        ImportBatch.objects.select_for_update()
        .filter(source=source, status=ImportBatch.Status.WAITING)
        .order_by("id")
        .first()
    )
    if batch is None:
        return None

    try:
        with transaction.atomic():
            batch.result = save_batch(batch)
        batch.status = ImportBatch.Status.DONE
        batch.payload = {}
        logger.info("Пакет %s: %s", batch.batch_id, batch.result)
    except Exception:
        batch.status = ImportBatch.Status.FAILED
        logger.exception("Пакет %s не завантажено", batch.batch_id)
    batch.finished_at = timezone.now()
    batch.save()
    return batch


def process_batches(source: str) -> int:
    """Обробити всі пакети."""
    count = 0
    while process_next(source):
        count += 1
    if count:
        products = Product.objects.filter(source=source)
        clear_products_cache(products.values_list("pk", flat=True))
        clear_pages_cache()
    return count
