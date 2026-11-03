import json
import time
import urllib.parse
import urllib.request
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from catalog.models import Category, Product

API = 'https://commons.wikimedia.org/w/api.php'
HEADERS = {'User-Agent': 'HillelLearningProject/1.0 (igormiro78@gmail.com)'}

CATEGORIES = {
    'electronics': ('Електроніка', None),
    'laptops': ('Ноутбуки', 'electronics'),
    'smartphones': ('Смартфони', 'electronics'),
    'headphones': ('Навушники', 'electronics'),
}

PRODUCTS = [
    ('LAP-HP-PAV15', 'Ноутбук HP Pavilion 15', 'laptops', 30000, 10,
     '15.6" FHD, Intel Core i5, 16 ГБ RAM, SSD 512 ГБ, Windows 11', 'File:HP Pavilion 15 cs3095nr.jpg'),
    ('LAP-LEN-TP', 'Ноутбук Lenovo ThinkPad T430', 'laptops', 16000, 2,
     '14", Intel Core i5, 8 ГБ RAM, SSD 256 ГБ, бізнес-серія', 'File:ThinkPad T430 (keyboard).jpg'),
    ('LAP-APL-MBA', 'Ноутбук Apple MacBook Air 13', 'laptops', 45000, 6,
     '13.6", Apple M2, 8 ГБ RAM, SSD 256 ГБ, macOS', 'File:M2 Macbook Air Starlight model.jpg'),
    ('LAP-ASUS-ZB', 'Ноутбук ASUS ZenBook 14', 'laptops', 38000, 4,
     '14" OLED, Intel Core Ultra 5, 16 ГБ RAM, SSD 512 ГБ', 'File:ASUS ZenBook Duo UX481FL.jpg'),
    ('PHN-APL-15', 'Смартфон Apple iPhone 15', 'smartphones', 42000, 5,
     '6.1" OLED, 128 ГБ, камера 48 Мп, USB-C', 'File:Apple iPhone 15.jpg'),
    ('PHN-SAM-S24', 'Смартфон Samsung Galaxy S24', 'smartphones', 36000, 7,
     '6.2" AMOLED 120 Гц, 256 ГБ, 8 ГБ RAM', 'File:Samsung Galaxy S24 (webtekno) 008.png'),
    ('PHN-XIA-RN12', 'Смартфон Xiaomi Redmi Note 12', 'smartphones', 7000, 20,
     '6.67" AMOLED 120 Гц, 128 ГБ, камера 50 Мп', 'File:Redmi Note 12 front.jpg'),
    ('PHN-GGL-P8', 'Смартфон Google Pixel 8', 'smartphones', 30000, 3,
     '6.2" OLED, 128 ГБ, чистий Android', 'File:Google Pixel 8 Rose rear.jpg'),
    ('HP-SONY-XM3', 'Навушники Sony WH-1000XM3', 'headphones', 9000, 8,
     'Бездротові, активне шумозаглушення, до 30 годин', 'File:Sony-WH-1000XM3-kabellose-Bluetooth-Noise-Cancelling-Kopfhoerer.jpg'),
    ('HP-APL-APP2', 'Навушники Apple AirPods Pro 2', 'headphones', 10500, 12,
     'TWS, активне шумозаглушення, USB-C кейс', 'File:AirPods Pro case.jpg'),
]


def find_photo(query: str) -> tuple[bytes, str] | None:
    """Photo by exact title from Wikimedia Commons"""
    params = {
        'action': 'query', 'format': 'json', 'prop': 'imageinfo',
        'iiprop': 'url|extmetadata', 'iiurlwidth': 600, 'titles': query,
    }
    request = urllib.request.Request(f'{API}?{urllib.parse.urlencode(params)}', headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        pages = json.load(response).get('query', {}).get('pages', {})
    for page in pages.values():
        info = page['imageinfo'][0]
        license_name = info['extmetadata'].get('LicenseShortName', {}).get('value', '')
        if 'thumburl' not in info:
            continue
        photo = urllib.request.Request(info['thumburl'], headers=HEADERS)
        with urllib.request.urlopen(photo, timeout=30) as response:
            return response.read(), f'{page["title"]}, {license_name}'
    return None


class Command(BaseCommand):
    help = 'Fill catalog with real products and photos from Wikimedia Commons'

    def add_arguments(self, parser) -> None:
        parser.add_argument('--reset', action='store_true', help='delete products and categories first')

    def handle(self, *args, **options) -> None:
        if options['reset']:
            Product.objects.all().delete()
            Category.objects.all().delete()
        categories: dict[str, Category] = {}
        for slug, (name, parent_slug) in CATEGORIES.items():
            parent = categories.get(parent_slug) if parent_slug else None
            categories[slug], _ = Category.objects.update_or_create(
                slug=slug, defaults={'name': name, 'parent': parent},
            )
        for sku, name, category_slug, price, stock, description, query in PRODUCTS:
            slug = sku.lower()
            product, _ = Product.objects.update_or_create(sku=sku, defaults={
                'name': name, 'slug': slug, 'category': categories[category_slug],
                'price': Decimal(price), 'stock': stock, 'description': description,
            })
            try:
                time.sleep(1)
                photo = find_photo(query)
            except OSError as error:
                self.stderr.write(f'{sku}: фото не завантажено ({error})')
                continue
            if photo is None:
                self.stderr.write(f'{sku}: фото не знайдено')
                continue
            content, source = photo
            extension = 'png' if source.lower().split(',')[0].endswith('.png') else 'jpg'
            product.image.save(f'{slug}.{extension}', ContentFile(content), save=False)
            product.description = f'{description}\nФото: Wikimedia Commons, {source}'
            product.save()
            self.stdout.write(f'{sku}: {name} — {source}')
