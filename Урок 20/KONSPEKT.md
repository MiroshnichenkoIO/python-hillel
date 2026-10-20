# Урок 20 — Бізнес-логіка: моделі для e-commerce та кошик товарів

Конспект розібраного. Поповнюється по ходу заняття.

Практика — `Урок 20/практика/ecommerce_shop/` (Django 6.1.1, SQLite, порт 8000).

---

## 0. Повторення уроку 19 — Docker Compose та PostgreSQL

### 0.1. Навіщо Compose

`docker run` з прапорцями руками — для одного контейнера. Сайт + база +
мережа + том — це кілька сервісів, які описуються **одним файлом**
`docker-compose.yml` і піднімаються однією командою `docker compose up -d`.

### 0.2. Ключові слова compose-файлу

| Ключ | Що робить |
|---|---|
| `services` | список контейнерів (`web`, `db`) |
| `environment` / `env_file` | змінні оточення; паролі — у `.env`, не в git |
| `networks` | сервіси бачать один одного **за іменем** (`db`, а не `localhost`) |
| `volumes` | том (`pgdata`) — дані переживають видалення контейнера |
| `depends_on` + `condition: service_healthy` | `web` чекає, поки `db` справді готова |
| `healthcheck` | команда, що перевіряє «готовий?» (`pg_isready`) |

### 0.3. Дані і том

- `docker compose down` — контейнери й мережа зникають, **том лишається**;
- `docker compose down -v` — зникає і том, тобто **вся база**;
- SQLite у шарі контейнера не переживає `docker rm`; PostgreSQL у томі —
  переживає.

### 0.4. `docker-demo-app` (FastAPI + PostgreSQL)

Модель `VisitLog`, `init_db()` на старті, лічильник візитів у `GET /`,
`GET /logs`, заголовок із `APP_TITLE`. Перевірка: `down` → `up` → лічильник
**продовжився** (13 → 14), а не почався з 1.

### 0.5. Питання для самоперевірки

1. Чому в контейнері `web` хост бази — `db`, а не `localhost`?
2. Чим `depends_on: [db]` відрізняється від `condition: service_healthy`?
3. Що переживе `docker compose down`, а що — `down -v`?
4. Де в `docker-demo-app` береться пароль до бази і чому його немає в git?
5. Як зрозуміти, що лічильник візитів справді лежить у PostgreSQL, а не в
   пам'яті процесу?

### 0.6. Місток до уроку 20 — база є, а що в ній лежить?

Інфраструктура (контейнери, PostgreSQL, том) готова, але в `ministore` усе
ще **вітрина**: `Category`, `Product`, `Review`. Купити нічого не можна.
Урок 20 — про те, що лежить *всередині* бази інтернет-магазину:

- моделі **бізнес-логіки**: кошик, позиція кошика, замовлення, позиція
  замовлення;
- гроші й кількість: `DecimalField`, `PositiveIntegerField`,
  `unique_together`, `F()`, транзакції;
- **кошик**: у сесії (гість) чи в базі (залогінений) і як перенести з
  одного в інше.

Як у 1С: `Category`/`Product` — довідники (Номенклатура), кошик — тимчасовий
документ, замовлення — проведений документ «Реалізація» з табличною частиною.

---

## 1. Що таке бізнес-логіка

Модель з уроків 10–12 лише *зберігає* дані. Бізнес-логіка — правила
предметної області: «не можна замовити більше, ніж є на складі»,
«ціна в замовленні не змінюється, коли змінилась у каталозі», «сума =
сума позицій».

Правило: **правила живуть у моделях і сервісах, а не у view і шаблонах**.
View лише приймає запит і викликає метод. Тоді ті самі правила працюють і
з сайту, і з адмінки, і з API.

---

## 2. Моделі e-commerce

```
Category 1───* Product
Cart 1───* CartItem *───1 Product
Order 1───* OrderItem *───1 Product
```

| Модель | Навіщо | Як у 1С |
|---|---|---|
| `Category`, `Product` | каталог | довідник Номенклатура |
| `Cart` + `CartItem` | що клієнт набрав, ще не купив | чернетка документа |
| `Order` + `OrderItem` | факт покупки | документ + табличні частини |

### 2.1. Гроші — тільки `DecimalField`

```python
price = models.DecimalField(max_digits=10, decimal_places=2)
```

`float` не годиться: `0.1 + 0.2 == 0.30000000000000004`. У `Decimal`
`Decimal('0.1') + Decimal('0.2') == Decimal('0.3')`. Рядок створюється з
**рядка**: `Decimal('19.99')`, а не `Decimal(19.99)`.

### 2.2. Кількість і валідація

`PositiveIntegerField` не пустить мінус на рівні бази, але `0` пустить;
для «щонайменше 1» додають `MinValueValidator(1)`.

### 2.3. `unique_together` / `UniqueConstraint`

Один товар у кошику — **один рядок**, а не десять:

```python
class Meta:
    constraints = [
        models.UniqueConstraint(fields=['cart', 'product'], name='uniq_cart_product'),
    ]
```

Додаємо ще раз — збільшуємо `quantity` (`get_or_create` + `F('quantity') + n`).

### 2.4. Ціна-знімок в `OrderItem`

В `OrderItem` зберігають **свою** `price` (копію ціни на момент покупки).
Інакше після зміни ціни в каталозі стара історія замовлень «переоцінюється».
Так само назва: товар можуть видалити, а замовлення має лишитись → `on_delete=PROTECT`
для `product` або знімок назви.

### 2.5. Статуси замовлення

```python
class Status(models.TextChoices):
    NEW = 'new', 'Нове'
    PAID = 'paid', 'Оплачене'
    SHIPPED = 'shipped', 'Відправлене'
    CANCELLED = 'cancelled', 'Скасоване'
```

---

## 3. Кошик

Два підходи:

| | Сесія | База (`Cart`) |
|---|---|---|
| Гість | так | потрібен `session_key` |
| Переживе вихід / інший пристрій | ні | так |
| Навантаження на базу | нуль | запит на кожну дію |

Практика (`ecommerce_shop`) — кошик у сесії (клас `Cart`), замовлення — у базі.
Сесійний кошик зберігає лише `{product_id: quantity}` (не `Decimal`: JSON
у сесії його не зможе). Ціну беремо з бази на момент показу.

### 3.1. Операції

`add(product, quantity)`, `remove(product)`, `__iter__` (позиції з
товаром і сумою), `__len__` (кількість штук), `total()`, `clear()`.

### 3.2. Оформлення замовлення

Все в `transaction.atomic()`: створити `Order`, `OrderItem`-и з ціною-знімком,
зменшити `stock` (`F('stock') - qty`), очистити кошик. Якщо будь-який крок
впав — відкотити все.

---

## 4. Питання для самоперевірки

1. Чому ціна в `OrderItem` — окреме поле, а не `item.product.price`?
2. Чому гроші не зберігають у `float`?
3. Що станеться без `UniqueConstraint(cart, product)`?
4. Навіщо `transaction.atomic()` при оформленні замовлення?
5. Чому в сесії зберігають `product_id`, а не ціну?

---

## 5. Практика `ecommerce_shop` — що перевірено

`manage.py test` → 5 тестів, `OK`:

| Тест | Що доводить |
|---|---|
| `test_cart_add_and_total` | 2 + 1 шт. по 199.99 → `len` 3, сума `599.97` (Decimal) |
| `test_cart_limited_by_stock` | додали 99, на складі 5 → у кошику 5 |
| `test_checkout_snapshot_and_stock` | після замовлення `stock` 5 → 3, кошик порожній; ціну в каталозі змінили на 1.00 — сума замовлення лишилась `399.98` |
| `test_empty_cart` | порожній кошик → `EmptyCartError` |
| `test_rollback_on_out_of_stock` | не вистачило товару посеред замовлення → `Order` не створено (відкат `atomic`) |

Файли: `catalog/models.py` (каталог), `cart/cart.py` (клас `Cart`),
`orders/models.py` + `orders/services.py` (`create_order`), тонкі view у кожному додатку.

**Важно:** у тесті `test_empty_cart` спочатку робимо `client.get`, щоб
з'явилась сесія — без запиту `client.session` порожній об'єкт без ключа.

---

## 6. За викладачем: старт `ecommerce_shop`

Скриншот 20 жовтня 2026: у PyCharm створено порожній проєкт
`ecommerce_shop` (`C:\Users\User\PycharmProjects\ecommerce_shop`) із
`.venv` на Python 3.11; у терміналі встановлено `pillow` 13.0.0.

### 6.1. Навіщо `pillow`

`ImageField` (фото товару) потребує бібліотеки Pillow. Без неї
`makemigrations` падає з помилкою «Cannot use ImageField because Pillow
is not installed».

```python
image = models.ImageField(upload_to='products/', blank=True)
```

### 6.2. Що потрібно разом з `ImageField`

```python
# settings.py
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# urls.py
from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

`media/` додати в `.gitignore`. Файли користувачів — не код.

### 6.3. Три додатки, як у викладача

Скриншот 19:33: у терміналі

```
python manage.py startapp catalog
python manage.py startapp cart
python manage.py startapp orders
```

і в `settings.py` додається `INSTALLED_APPS += ['catalog', 'cart', 'orders']`
(на екрані викладач друкує назви рядками, з помилкою `'ca'` на льоту).
Поділ за відповідальністю:

| Додаток | Що в ньому | Як у 1С |
|---|---|---|
| `catalog` | `Category`, `Product` | довідники |
| `cart` | кошик (клас `Cart`, сесія) | чернетка |
| `orders` | `Order`, `OrderItem` | документ із таб. частиною |

Залежності йдуть в один бік: `cart` і `orders` знають про `catalog`, а
`catalog` — ні. Практика `ecommerce_shop` перероблена за цією схемою
(5 тестів, `OK`). Кошик у шаблонах доступний скрізь через
`cart.context_processors.cart` (додано в `TEMPLATES`), спільний
`templates/base.html` лежить у корені проєкту (`DIRS`).

**Важно:** `startapp` створює порожні `tests.py` у кожному додатку — тести
я лишив в `orders/tests.py`, бо вони перевіряють весь шлях до замовлення.

### 6.4. `urls.py`: роздача медіа

Скриншот 19:36: викладач дописує в `ecommerce_shop/urls.py` імпорти
`from django.conf import settings` і
`from django.conf.urls.static import static` (рядок `if settings.DEBUG:`
ще не дописаний). Це той самий блок, що в 6.2: без нього завантажені
картинки за адресою `/media/...` не відкриються.

У практиці це вже є: `MEDIA_URL`/`MEDIA_ROOT` у `settings.py`, `static(...)`
у `urls.py` під `if settings.DEBUG`, `requirements.txt` (Django, pillow).
`static()` працює **лише при `DEBUG = True`**; у проді медіа віддає nginx.

### 6.5. `catalog/models.py`: вкладені категорії

Скриншот 19:40, перша модель викладача:

```python
from django.db import models
from django.urls import reverse   # знадобиться для get_absolute_url


class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name="Category Name")
    slug = models.SlugField(max_length=100, verbose_name="Category Slug")
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True,
                               blank=True, related_name='children',
                               verbose_name="Parent Category")
```

- **`ForeignKey('self', ...)`** — зв'язок із тією ж таблицею: категорія має
  батьківську категорію. Так будується дерево «Електроніка → Телефони».
  Як у 1С — довідник з ієрархією (група/елемент).
- **`null=True, blank=True`** — у кореневої категорії батька немає.
  `null` — для бази, `blank` — для форм і адмінки.
- **`related_name='children'`** — `category.children.all()` дає підкатегорії
  (без нього було б `category_set`).
- **`on_delete=CASCADE`** — видалили батька → видалилися всі діти.
  **Важно:** для каталогу це небезпечно (одним кліком зникає гілка);
  `PROTECT` не дав би видалити непорожню категорію. Лишаємо як у викладача.
- `unique` з `name`/`slug` прибрано: однакові назви можливі в різних
  гілках («Аксесуари» у Телефонів і у Ноутбуків).
- `import reverse` вгорі — для `get_absolute_url()`, що викладач, імовірно,
  допише.

У практиці `Category` приведена до цього вигляду, міграції перегенеровано,
5 тестів `OK`.

### 6.6. `Category.get_absolute_url` і початок `Product`

Скриншот 19:45. `Category` отримує метадані й адресу сторінки:

```python
class Meta:
    ordering = ['name']
    verbose_name = "Категорія"
    verbose_name_plural = "Категорії"

def get_absolute_url(self):
    return reverse('catalog:product_list_by_category', args=[self.slug])
```

- `get_absolute_url` — стандартний метод Django: «де живе цей об'єкт на
  сайті». У шаблоні `{{ category.get_absolute_url }}`, у адмінці з'являється
  кнопка «Дивитись на сайті».
- `catalog:product_list_by_category` — ім'я маршруту **з простором імен**
  (`catalog:`). Для цього в `catalog/urls.py` обов'язково `app_name = 'catalog'`.
  Інакше `NoReverseMatch`.

`Product` (рядки 22–27, викладач ще пише):

```python
class Product(models.Model):
    category = models.ForeignKey(Category, related_name='products',
                                 on_delete=models.CASCADE, verbose_name="Категорія")
    name = models.CharField(max_length=200, verbose_name="Назва товару")
    slug = models.SlugField(max_length=200, db_index=True, verbose_name="URL Slug")
```

- `db_index=True` — індекс по `slug`: товар шукатимуть за адресою.
- `on_delete=CASCADE` — видалили категорію → зникли всі її товари
  (у моїй першій версії було `PROTECT`).

У практиці: `urls.py` каталогу — `app_name`, `''` і `'<slug:category_slug>/'`;
`views.product_list(request, category_slug=None)` показує товари категорії
й її підкатегорій; тест `test_category_url`; **6 тестів, `OK`**.

**Важно:** маршрут `<slug:category_slug>/` ловить будь-який один сегмент,
тому `include('catalog.urls')` у проєктному `urls.py` стоїть **останнім** —
інакше `/cart/` і `/orders/` потрапили б у каталог і дали б 404.

### 6.7. `Product`: артикул, зображення, опис

Скриншот 19:49. До `category`, `name`, `slug` додалось:

```python
sku = models.CharField(max_length=50, unique=True, verbose_name="Артикул (SKU)")
image = models.ImageField(upload_to="products/%Y/%m/%d", blank=True, verbose_name="Зображення")
description = models.TextField(blank=True, verbose_name="Опис")
price = models.DecimalField   # викладач ще пише
```

- **`sku`** (Stock Keeping Unit) — артикул, **унікальний**. Як «Артикул» у
  номенклатурі 1С: за ним товар шукають і звіряють з постачальником.
  Тому `slug` (для адреси) і `sku` (для обліку) — різні поля.
- **`upload_to="products/%Y/%m/%d"`** — файли лягають у
  `media/products/2026/10/20/...`: не накопичується тисяча файлів в одній
  папці. У базі зберігається лише шлях-рядок, сам файл — у `MEDIA_ROOT`.
  Саме тут потрібні `pillow` і `MEDIA_*` з 6.1–6.4.
- **`blank=True`** у `image` і `description` — можна не заповнювати.
- `slug`: `verbose_name` змінено на «URL-slug».

У практиці додано `sku`, `image`, `description`; у тестах товар створюється з
`sku='P-1'` (без нього `unique`-поле порожнім не лишиться — буде колізія).
6 тестів `OK`, міграції перегенеровано.

### 6.8. `Product`: ціна, залишок, службові поля

Скриншот 19:53, модель майже готова:

```python
price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Ціна (грн)")
stock = models.PositiveIntegerField(default=0, verbose_name="Залишок на складі")
is_active = models.BooleanField(default=True, verbose_name="Активний")
created_at = models.DateTimeField(auto_now_add=True, verbose_name="Створено")
updated_at = models.DateTimeField(auto_now=True, verbose_name="Оновлено")

class Meta:
    ordering = ['-created_at']
    indexes = []        # викладач ще пише
```

- **`DecimalField(max_digits=10, decimal_places=2)`** — гроші: до 10 цифр,
  з них 2 після коми, тобто максимум `99 999 999.99`. Не `float`.
- **`PositiveIntegerField`** — залишок не може бути від'ємним (база не
  пустить).
- **`is_active`** — «м'яке» вимкнення: товар не показуємо, але й не
  видаляємо (він може бути в старих замовленнях). Як «Помітка на видалення»
  у 1С.
- **`auto_now_add`** — час створення, ставиться один раз;
  **`auto_now`** — час останнього збереження, оновлюється при кожному
  `save()`.
- **`ordering = ['-created_at']`** — нові товари першими (мінус = за
  спаданням).
- **`indexes = []`** — список складених індексів (`models.Index(...)`),
  зміст викладач ще допише.

У практиці модель приведена до цього вигляду: `created_at`, `updated_at`,
`verbose_name`, `ordering = ['-created_at']`. Валідатор `MinValueValidator`
на `price` лишився мій (у викладача його немає). 6 тестів `OK`.

### 6.9. `Product.Meta`: індекси, `__str__`, адреса товару

Скриншот 19:55:

```python
class Meta:
    ordering = ['-created_at']
    indexes = [
        models.Index(fields=['id', 'slug']),
        models.Index(fields=['sku']),
    ]
    verbose_name = "Товар"
    verbose_name_plural = "Товари"

def __str__(self):
    return f'{self.name} ({self.sku})'

def get_absolute_url(self):
    return reverse('catalog:product_detail', args=[self.slug])
```

- **Індекс** — відсортований «покажчик» по полях: пошук за ними не
  перебирає всю таблицю. Як індексація реквізитів у 1С. Платимо місцем і
  швидкістю запису, виграємо швидкістю читання.
- `Index(fields=['id', 'slug'])` — складений: для запитів «за id і slug».
- **Важно:** окремий `Index(fields=['sku'])` зайвий — `unique=True` уже
  створює індекс. Лишаємо як у викладача, але знати треба.
- `__str__` тепер показує артикул: у адмінці «Телефон (P-1)».
- `get_absolute_url` веде на `catalog:product_detail` — **такого маршруту ще
  не було**: потрібні `path` у `catalog/urls.py`, view і шаблон картки.

У практиці додано: індекси, `verbose_name`, `__str__`, маршрут
`product/<slug:slug>/`, view `product_detail`, шаблон
`catalog/product_detail.html` (з фото, якщо є), посилання з каталогу на
картку; 7 тестів, `OK`.

**Важно:** `slug` у моделі не `unique`, тому два товари з однаковим slug
дали б `MultipleObjectsReturned` на `get()`. У view використано
`filter(...).first()` + `Http404`; надійніше зробити `slug` унікальним або
шукати за `id` + `slug` (для цього, імовірно, і складений індекс).

### 6.10. `orders/models.py`: покупець `Customer`

Скриншот 19:58, викладач переходить у додаток `orders`:

```python
from django.conf import settings

class Customer(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='customer_profile', null=True, blank=True,
                                verbose_name="Customer Profile")
    first_name = models.CharField(verbose_name="First Name", max_length=50)
    last_name = models.CharField(verbose_name="Last Name", max_length=50)
    email = models.EmailField(verbose_name="Email", max_length=50)
```

(на екрані в останньому рядку друкується `_models.EmailField` — опечатка,
PyCharm підкреслює червоним.)

- **`OneToOneField`** — зв'язок «один до одного»: одному користувачу
  Django — один профіль покупця. Як окремий довідник «Контрагенти»
  поряд зі «Користувачами» в 1С.
- **`settings.AUTH_USER_MODEL`**, а не `User` напряму — так Django бере
  модель користувача з налаштувань (її можна підмінити своєю). Правильний
  спосіб посилатись на користувача в моделях.
- **`null=True, blank=True`** — покупець може оформити замовлення **без
  акаунта** (гість): профіль є, користувача немає.
- **`related_name='customer_profile'`** — з боку користувача:
  `request.user.customer_profile`.
- **`on_delete=CASCADE`** — видалили користувача → зник і профіль.
- Пояснення, навіщо `Customer` окремо від `User`: у `User` лише логін і
  пароль; ім'я, прізвище й пошту для доставки тримаємо в профілі.

**Важно:** у моїй практиці `Order` поки зберігає `customer_name` і `email`
рядками. Коли викладач зв'яже `Order` з `Customer` (`ForeignKey`), перероблю.
У терміналі викладача посилання на документацію `en/5.2`, тобто в нього
**Django 5.2**, у практиці — 6.1.1; для цих моделей різниці немає.

У практиці `Customer` додано, зареєстровано в адмінці, тест
`test_customer_profile`; 8 тестів `OK`.

### 6.11. `Customer`: контакти, адреса, `Meta`

Скриншот 20:00, до `first_name`, `last_name`, `email` додано:

```python
phone = models.CharField(verbose_name="Phone", max_length=20)
address = models.CharField(verbose_name="Address", max_length=100)
city = models.CharField(verbose_name="City", max_length=50)
created_at = models.DateTimeField(verbose_name="Created at", auto_now_add=True)

class Meta:
    verbose_name = "Customer Profile"
    verbose_name_plural = "Customer Profiles"

def __str__(self):
    return f'{self.first_name} {self.last_name}'
```

- **`phone` — `CharField`, а не число:** телефон це рядок (`+380...`, ведучі
  нулі, плюс), арифметики з ним немає.
- `address` і `city` — дані для доставки, тому в профілі покупця, а не в
  `User`.
- `created_at` з `auto_now_add` — дата реєстрації профілю.
- **`Meta`** — назви в адмінці («Customer Profiles»).
- `__str__` повертає «Ім'я Прізвище» — так покупця видно в списках.

**Важно:** без `blank=True` ці поля **обов'язкові у формах і адмінці**
(`email`, `phone`, `address`, `city`). Але на рівні бази `CharField` порожній
рядок пускає, тому `Customer.objects.create(first_name=..., ...)` без
`phone` не впаде — валідація працює лише через форму або `full_clean()`.

У практиці поля додано, тест `test_customer_profile` оновлено; 8 тестів `OK`.

### 6.12. `catalog/admin.py`

Скриншот 20:01 (на екрані Zoom «Бізнес-логіка: моделі для e-commerce та
кошик товарів», Python Pro with AI, викладач Володимир Мзоков):

```python
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'parent')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'sku', 'price', 'stock', '...', 'category')
    prepopulated_fields = {'slug': ('name',)}
```

- **`@admin.register(Model)`** — те саме, що `admin.site.register(...)`, але
  декоратором над класом.
- **`list_display`** — які колонки показує список у адмінці (як «Список
  форми» довідника в 1С). `parent` у категорій — видно, де вона в дереві.
- **`prepopulated_fields = {'slug': ('name',)}`** — поки вводиться назва,
  `slug` заповнюється сам (транслітерація в адресу).
- У `ProductAdmin` викладач друкує ще одну колонку між `stock` і
  `category` (порожні лапки `''` на екрані). У практиці стоїть `is_active`.

**Важно:** після коми в `prepopulated_fields = {'slug': ('name',)}` на
екрані зайва дужка/кома підкреслена червоним — це недописаний рядок.

У практиці `catalog/admin.py` приведено до цього вигляду; `check` без
помилок, 8 тестів `OK`.

### 6.13. `orders/admin.py`: `CustomerAdmin` і пошук

Скриншот 20:04:

```python
@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'email', 'phone', 'city')
    search_fields = ('first_name', 'last_name', 'email', 'phone')
```

- **`search_fields`** — додає в адмінці рядок пошуку над списком. Шукає
  за **усіма** вказаними полями (`LIKE '%...%'`, «або» між полями).
  У 1С — «Быстрый отбор» / поиск по строке.
- Для `OneToOne` на `user` у колонках потреби немає: профіль зручніше
  впізнавати за ім'ям і контактами.
- Чим пошук корисний менеджеру: ввести `0501234567` або частину прізвища.

**Важно:** на `phone`/`email` індексу немає, тому на великій таблиці
`LIKE '%...%'` повільний (повне сканування). Для тисяч покупців це
непомітно, для мільйонів — потрібен інший підхід (пошукова система).

У практиці `CustomerAdmin` приведено до цього вигляду; 8 тестів `OK`.

## 7. Міграції

Моделі `catalog` і `orders` описані — тепер їх треба перетворити на таблиці.

```powershell
python manage.py makemigrations     # Django порівнює models.py з минулими міграціями
python manage.py migrate            # виконує міграції в базі
```

Порядок і ролі:

| Команда | Що робить | Як у 1С |
|---|---|---|
| `makemigrations` | пише файл `0001_initial.py` у `<app>/migrations/` — **план** змін | «Конфігурація → зберегти» (опис структури) |
| `sqlmigrate catalog 0001` | показує SQL цієї міграції, нічого не виконує | перегляд запитів реструктуризації |
| `migrate` | виконує план у базі | «Обновить конфигурацию базы данных» |
| `showmigrations` | `[X]` — застосована, `[ ]` — ні | |

### 7.1. Що вийшло в практиці (20 жовтня 2026)

`makemigrations` → `catalog/0001_initial.py` (Category, Product),
`orders/0001_initial.py` (Customer, Order, OrderItem). `migrate`:

```
Applying catalog.0001_initial... OK
Applying orders.0001_initial... OK
Applying sessions.0001_initial... OK
```

(перед ними — стандартні `auth`, `admin`, `contenttypes`.)

`sqlmigrate catalog 0001` для `Product` показує реальний SQL:

```
"sku"   varchar(50) NOT NULL UNIQUE
"stock" integer unsigned NOT NULL CHECK ("stock" >= 0)
"parent_id" bigint NULL REFERENCES "catalog_category" ("id")
CREATE INDEX "catalog_pro_id_a44864_idx" ON "catalog_product" ("id", "slug")
CREATE INDEX "catalog_pro_sku_2c4c34_idx" ON "catalog_product" ("sku")
```

Тут видно, що пояснювалось раніше: `PositiveIntegerField` стає
`CHECK (stock >= 0)`, `ForeignKey` — `..._id` із `REFERENCES`,
`models.Index` — `CREATE INDEX`, а `parent` у `Category` — посилання на
ту саму таблицю.

### 7.2. Правила

- Файли міграцій **у git** (це історія схеми), `db.sqlite3` — **ні**
  (`.gitignore`).
- Змінили модель → знову `makemigrations` (нова `0002_...`), а не
  редагувати стару. Стару редагують лише поки вона ніде не застосована.
- Порядок залежностей: `orders` залежить від `catalog` (`OrderItem` →
  `Product`), тому в `orders/0001_initial.py` є
  `dependencies = [('catalog', '0001_initial'), ...]`.

**Важно:** у процесі підготовки уроку я кілька разів видаляв
`0001_initial.py` і створював заново — так можна **лише до першого
`migrate`** на справжній базі. Після цього міграції не видаляють: база
вважає їх виконаними, і розбіжність дасть помилки.

Далі: `createsuperuser` і `runserver`, додати категорії й товари в адмінці.

## 8. Адмінка в роботі

Скриншот 20:06: `http://127.0.0.1:8000/admin/catalog/category/add/`, у
викладача міграції пройшли без помилок, сайт працює.

Що видно:

- **бокове меню** за додатками: *Authentication and authorization*
  (Groups, Users), *Catalog* (Категорії, Товари), *Orders* (Customer
  Profiles). Назви беруться з `verbose_name_plural` моделей — звідси
  змішані мови: «Категорії»/«Товари» українською (6.6, 6.9), «Customer
  Profiles» англійською (6.11).
- **форма «Add Категорія»**: Category Name, Category Slug, Parent Category —
  підписи це `verbose_name` полів.
- біля `Parent Category` три значки: олівець (змінити вибрану), плюс
  (створити нову категорію прямо тут), око (переглянути). Так Django
  показує поле `ForeignKey`.
- `Parent Category` не жирний — поле необов'язкове (`blank=True`), а
  `Name` і `Slug` жирні — обов'язкові.
- `Orders` містить лише `Customer Profiles`: `Order`/`OrderItem` у
  викладача ще не зареєстровані (їх ще немає).

Порядок наповнення: спочатку **кореневі категорії** (без батька), потім
вкладені, потім товари (товар вимагає існуючу категорію).

### 8.1. Список товарів в адмінці

Скриншот 20:11: викладач додав через адмінку два товари (ноутбук HP
Pavilion 15, артикул `CS03379897`, 30000,00 грн, залишок 10; Lenovo 340,
16000,00 грн, залишок 2) — **ноутбук із фото**. Повідомлення «The Товар ...
was added successfully» і в рядку є `Show counts`.

Що з'явилося у списку порівняно з 6.12:

```python
list_display = ('name', 'sku', 'price', 'stock', 'is_active', 'created_at', 'category')
list_editable = ('price', 'stock', 'is_active')
list_filter = ('is_active', 'created_at', 'category')
```

- **`list_editable`** — ціна, залишок і «Активний» правляться **прямо в
  списку**, одна кнопка `Save` на всі рядки. Зручно для швидкої зміни цін.
  Поле з посиланням на картку (`name`) редагованим бути не може.
- **`list_filter`** — праворуч панель: *За Активний* (All/Yes/No),
  *За Створено* (Today/Past 7 days/This month/This year), *За Категорія*
  (Ноутбуки, Смартфони). `Show counts` показує, скільки товарів у кожному
  варіанті.
- Список відсортований за `created_at` (стрілка в заголовку «Створено») —
  це `ordering = ['-created_at']` з `Meta` (6.8): новий товар першим.
- Категорії «Ноутбуки» і «Смартфони» в нього створені.

**Важно:** фото зберігається за шляхом `upload_to="products/%Y/%m/%d"`
(6.7), тобто файл ніде не в базі, а в `media/products/2026/10/20/`.
Якщо в браузері картинка не відкривається — перевірити `MEDIA_ROOT` і
`static(...)` в `urls.py` (6.4).

У практиці: `list_editable` і `list_filter` додані, новий тест
`test_product_image_upload` завантажує справжній PNG (через Pillow) у
тимчасову папку й перевіряє шлях `products/РРРР/ММ/ДД/...` і що картка
товару показує його адресу. **9 тестів, `OK`.**

## 9. Кошик: клас `Cart` (cart/cart.py)

Скриншот 20:16, викладач починає кошик:

```python
from decimal import Decimal
from django.conf import settings
from catalog.models import Product


class Cart:
    def __init__(self, request):
        """Initialise the cart."""
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            cart = self.session[settings.CART_SESSION_ID] = {}
```

(на екрані ще випадковий імпорт `from django.contrib.sites import requests` —
PyCharm підставив сам; він сірий, тобто не використовується, видаляється.)

- **Кошик — це клас, а не модель.** Він не створює таблицю: дані лежать у
  **сесії** користувача (`request.session`), яка живе між запитами.
- **`__init__(self, request)`** — клас бере сесію з запиту. Звідси виклик
  `Cart(request)` у кожній view.
- **`settings.CART_SESSION_ID`** — ключ, під яким кошик лежить у сесії
  (значення задаємо самі в `settings.py`, у практиці `'cart'`). Ключ у
  налаштуваннях, а не «зашитий» в коді: легко змінити в одному місці.
- `self.session.get(...)` — є кошик? Ні → створюємо порожній словник
  `{}` і кладемо в сесію.
- Структура словника: `{ "id товару": кількість }`.

Як у 1С: сесія — «параметры сеанса», кошик — структура в них, що живе, поки
відкритий сеанс.

**Важно:** Django зберігає сесію лише якщо її помітили зміненою. Зміна
всередині вкладеного словника цього **не** помічає — тому в методах кошика
потрібно `self.session.modified = True` (у практиці — `_save()`).

У практиці `Cart` приведено до цього вигляду: `Cart(request)` замість
`Cart(request.session)` у view, context processor і в `orders`;
`CART_SESSION_ID = 'cart'` у `settings.py`. Тести підставляють
замість `request` об'єкт із `.session`. **9 тестів, `OK`.**

## 10. Наповнення каталогу з інтернету

За проханням «з нета заповни» — команда
`python manage.py seed_catalog --reset`:

- 4 категорії (Електроніка → Ноутбуки / Смартфони / Навушники), 10 товарів
  із реальними назвами, артикулами, характеристиками;
- фото беруться з **Wikimedia Commons** (вільні ліцензії CC BY / CC BY-SA /
  CC0); автор і ліцензія записуються в `description` кожного товару;
- ціни **орієнтовні** (вигадані для навчання, не прайс магазину).

**Важно:** це фото *схожих* моделей, не обов'язково саме тієї
модифікації (напр., у `ThinkPad T430` — фото клавіатури, у `HP Pavilion 15`
— модель `cs3095nr`). Для навчального сайту підходить; для реального магазину
фото беруть у постачальника.

### 9.1. `Cart.add` і структура кошика

Скриншот 20:18, у `__init__` додано `self.cart = cart`, далі метод:

```python
def add(self, product, quantity=1, override_quantity=False):
    """Add a product to the cart."""
    product_id = str(product.id)
    if product_id not in self.cart:
        self.cart[product_id] = {
            'quantity': 0,
            'price': str(product.price),   # викладач ще пише далі
        }
```

Структура кошика в сесії тепер:

```python
{ "5": {"quantity": 2, "price": "30000.00"},
  "7": {"quantity": 1, "price": "42000.00"} }
```

- **Ключ — `str(product.id)`**, а не число: сесія зберігається як JSON, а
  ключі JSON-словника завжди рядки. Числовий ключ після перезавантаження
  сесії став би рядком, і `5 in cart` перестало б працювати.
- **`'price': str(product.price)`** — ціна **рядком**, бо `Decimal` у JSON
  не потрапляє (`TypeError: Object of type Decimal is not JSON serializable`).
  Назад у `Decimal` її перетворюють при читанні.
- Ціна запам'ятовується **в момент додавання** — знімок, як `OrderItem.price`
  (2.4): якщо в каталозі ціна зміниться, кошик покаже стару.
- **`override_quantity`**: `False` — додати до наявного (кнопка «У кошик»),
  `True` — встановити точне число (поле «кількість» у самому кошику).
- Далі в нього (стандартна схема): `save()` (`session.modified = True`),
  `remove()`, `__iter__`, `__len__`, `get_total_price()`, `clear()`.

У практиці `Cart` переписано саме в цій структурі: `self.cart`,
`add(product, quantity=1, override_quantity=False)`, `save`, `remove`,
`__iter__` (додає `product`, `price` як `Decimal`, `total_price`), `__len__`,
`get_total_price()`, `clear()`. Додано обмеження «не більше, ніж на складі»
(у викладача його немає). У шаблонах `row.subtotal` → `row.total_price`,
`cart.total` → `cart.get_total_price`; `OrderItem.price` береться зі
знімка кошика. **9 тестів, `OK`.**

**Важно:** частина методів (`__iter__`, `get_total_price` тощо) — моя
реалізація за стандартною схемою, викладач їх ще не показав. Коли покаже,
звіримо.

### 9.2. `add` до кінця, `save`, початок `remove`

Скриншот 20:21. `add` завершено двома гілками:

```python
if override_quantity:
    self.cart[product_id]['quantity'] = quantity     # встановити точне число
else:
    self.cart[product_id]['quantity'] += quantity    # додати до наявного

def save(self):
    """Save the cart."""
    self.session.modified = True

def remove(self, product):
    """Remove a product from the cart."""
    ...                                              # викладач ще пише
```

- **`save()`** — єдине місце, де сесію позначають зміненою. Django не бачить
    змін усередині вкладеного словника (`cart[id]['quantity'] += 1`), а
    `session.modified = True` змушує зберегти сесію в кінці запиту. Без
    нього кошик «забуває» додане.
  Біля `save` у PyCharm підпис `1 usage` — метод уже десь викликається.
- **`remove`** — на екрані друкується тіло, PyCharm підказує
  `product_ids`/`property`, тобто далі буде змінна з ідентифікатором
  товару; стандартно це `product_id = str(product.id)`, `del self.cart[product_id]`
  (якщо ключ є) і `self.save()`.

**Важно:** після `self.cart[id]['quantity'] += quantity` обов'язково
`self.save()` у кінці `add`, інакше зміна не збережеться, хоч код
не впаде. У моїй практиці це зроблено; на екрані викладача виклик
`save()` у `add` ще не видно.

Практика вже відповідає цьому коду (`add`, `save`, `remove`) — змін, крім
підписів docstring, не потрібно; **9 тестів, `OK`.**

### 9.3. `remove` і початок `__iter__`

Скриншот 20:22. `remove` дописано:

```python
def remove(self, product):
    """Remove a product from the cart."""
    product_id = str(product.id)
    if product_id in self.cart:
        del self.cart[product_id]
        self.save()
```

- Спершу перевірка `in`: `del` неіснуючого ключа дає `KeyError`.
- `self.save()` стоїть **усередині** `if` — сесія позначається зміненою
  лише коли справді щось видалили.

`__iter__` (дозволяє `for item in cart`):

```python
def __iter__(self):
    """Iterate over the cart."""
    product_ids = self.cart.keys()
    products = Product.objects.filter(id__in=product_ids)   # один запит
    cart = self.cart.copy()
    for product in products:
        cart[str(product.id)]['quantity'] = cart[product.id]['quantity']   # викладач ще пише
```

- **`filter(id__in=product_ids)`** — один SQL-запит за всіма товарами
  кошика, а не по запиту на кожен (проти N+1, урок 17).
- Рядок 47 на екрані — незавершений: за змістом там має бути
  `cart[str(product.id)]['product'] = product` (підкласти в елемент об'єкт
  товару для шаблону).

**Важно (перевірено):** `self.cart.copy()` — **поверхнева** копія: зовнішній
словник новий, а внутрішні `{'quantity', 'price'}` — **ті самі** об'єкти, що
в сесії. Прогін:

```
copy: оригинал изменился -> True
JSON: Object of type object is not JSON serializable
deepcopy: оригинал изменился -> False
```

Тобто `item['product'] = product` або `item['price'] = Decimal(...)` потрапить
у справжню сесію, і при збереженні буде `TypeError: Object of type Product
is not JSON serializable`. Тому в практиці `copy.deepcopy(self.cart)`.
Якщо в викладача з'явиться така помилка — це вона.

### 9.4. `__iter__` до кінця

Скриншот 20:25:

```python
def __iter__(self):
    """Iterate over the cart."""
    product_ids = self.cart.keys()
    products = Product.objects.filter(id__in=product_ids)
    cart = self.cart.copy()
    for product in products:
        cart[str(product.id)]['product'] = product

    for item in cart.values():
        item['price'] = Decimal(item['price'])
        item['total_price'] = item['price'] * item['quantity']
        yield item
```

- Перший цикл підкладає в кожен елемент **об'єкт `Product`** — у шаблоні
  `item.product.name`, `item.product.image.url`.
- Другий цикл перетворює ціну з рядка в `Decimal` і рахує
  `total_price = ціна × кількість`.
- **`yield`** робить метод генератором: `for item in cart` у шаблоні
  віддає елементи по одному. Нижче викладач починає наступний метод
  (на екрані `ret...`), імовірно `__len__` чи `get_total_price`.

**Важно (перевірено на справжній сесії Django):**

```
copy     -> save FAIL: Object of type Decimal is not JSON serializable
deepcopy -> save OK
```

Через `self.cart.copy()` (поверхнева копія) `Decimal` і `Product` потрапляють
**у саму сесію**. Помилка з'являється не одразу, а коли сесія зберігається
в тому ж запиті після обходу кошика (`for item in cart`, а потім зміна
сесії, вхід, повідомлення). Тому можна довго не помічати. Виправлення:
`from copy import deepcopy` і `cart = deepcopy(self.cart)` (у практиці так).

У практиці `__iter__` уже такий, плюс пропуск елементів, чий товар
видалили з бази (інакше `KeyError: 'product'`). **9 тестів, `OK`.**

### 9.5. `__len__` і `get_total_price`

Скриншот 20:26:

```python
def __len__(self):
    """Return the number of items in the cart."""
    return sum(item['quantity'] for item in self.cart.values())

def get_total_price(self):
    """Return the total price of the cart."""
    return sum(Decimal(item['price']) * item['quantity'] for item in self.cart.values())
```

- **`__len__`** — `len(cart)` дає **кількість штук** (2 телефони + 1 ноутбук
  = 3), а не кількість рядків. Саме це показує `{{ cart|length }}` у шапці.
- **`get_total_price`** — сума за всіма позиціями: `Decimal(ціна) × кількість`.
  Ціну треба перетворити з рядка в `Decimal`, бо в сесії вона рядок.
- Обидва методи беруть дані **лише зі словника сесії**, у базу не ходять
  (на відміну від `__iter__`, що робить запит за товарами). Тому викликати
  їх у шапці кожної сторінки дешево.

**Важно:** `sum(...)` порожнього кошика поверне `0` (ціле число), а не
`Decimal('0.00')`; у шаблоні це видно як `0`. У практиці додано початкове
значення `Decimal('0')`. Ще одна тонкість: ціна береться зі знімка в сесії, тому
товар, видалений з каталогу, усе одно входить у суму, хоча в
`__iter__` його вже не буде.

У практиці `get_total_price` приведено до цього вигляду (раніше рахувалося
через `__iter__` і робило запит у базу). **9 тестів, `OK`.**

## 11. Форма і view додавання в кошик

Скриншот 20:34: у вкладках `forms.py` і `views.py` додатка `cart`.

```python
@require_POST
def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    form = CartAddProductForm(request.POST)
    if form.is_valid():
        cd = form.cleaned_data
        cart.add(product=product,
                 quantity=cd['quantity'],
                 override_quantity=cd['override'])
    return redirect('cart:cart_detail', cart_id=cart.id)   # на екрані
```

Форма `CartAddProductForm` (її вміст на екрані не показано; стандартна
схема, у практиці так):

```python
PRODUCT_QUANTITY_CHOICES = [(i, str(i)) for i in range(1, 21)]

class CartAddProductForm(forms.Form):
    quantity = forms.TypedChoiceField(choices=PRODUCT_QUANTITY_CHOICES, coerce=int)
    override = forms.BooleanField(required=False, initial=False, widget=forms.HiddenInput)
```

- **`@require_POST`** — GET на цей адрес дає 405. Додавання в кошик
  змінює дані, тому лише POST (з `{% csrf_token %}`).
- **`TypedChoiceField(coerce=int)`** — випадаючий список 1–20; прийшов рядок
  `"3"` → стало число `3`. Значення поза списком (99) форма **відхиляє**,
  кошик не змінюється.
- **`override`** — прихований прапорець: `False` у картці товару («додати»),
  `True` у самому кошику («встановити кількість»). Це той самий
  `override_quantity` з 9.1.
- **`form.cleaned_data`** — перевірені й перетворені дані; з нього, а не з
  сирого `request.POST`, беремо значення.
- **`'cart:cart_detail'`** — ім'я з простором імен, тому в `cart/urls.py`
  потрібен `app_name = 'cart'` (як `catalog:` у 6.6).

**Важно:** на екрані останній рядок —
`redirect('cart:cart_detail', cart_id=cart.id)`. Тут дві проблеми:
1. у класу `Cart` **немає** атрибута `id` → `AttributeError`;
2. у маршруту `cart_detail` немає параметра `cart_id`.
Імовірно, це недописаний рядок; правильно `redirect('cart:cart_detail')`.
Якщо в нього після «У кошик» з'явиться `AttributeError: 'Cart' object has no
attribute 'id'` — причина тут.

У практиці: `cart/forms.py`, `cart_add` через форму, `cart_remove` з
`product_id`, `app_name = 'cart'`, у шаблонах `{% url 'cart:cart_add' ... %}`
і випадаючий список замість поля числа. Нові тести: `override`, відхилення
неправильної форми (99), `remove`. **12 тестів, `OK`.**

### 11.1. `cart/urls.py`

Скриншот 20:38, викладач починає маршрути кошика:

```python
from django.urls import path
from . import views

urlpatterns = [
    path('', ...),      # недописано
]
```

- Над імпортами PyCharm показує `/cart/` — це префікс, під яким `cart.urls`
  підключено в проєктному `urls.py` (`path('cart/', include('cart.urls'))`).
  Тому `path('', ...)` тут означає адресу `/cart/`.
- Підкреслення в `from . import views` на екрані — не помилка коду, а
  відображення пробілів в редакторі під час набору; 5 червоних помилок
  зникнуть, коли він допише `path`.
- Наступні маршрути за схемою: `add/<int:product_id>/`,
  `remove/<int:product_id>/` та `app_name = 'cart'` (9–11).

У практиці `cart/urls.py` вже повний:

```python
app_name = 'cart'
urlpatterns = [
    path('', views.cart_detail, name='cart_detail'),
    path('add/<int:product_id>/', views.cart_add, name='cart_add'),
    path('remove/<int:product_id>/', views.cart_remove, name='cart_remove'),
]
```

## 12. Context processor кошика

Скриншот 20:41, новий файл `cart/context_processors.py`:

```python
from .cart import Cart


def cart(request):
    return {'cart': Cart(request)}
```

- **Context processor** — функція, що отримує `request` і повертає словник;
  Django **додає цей словник у контекст кожного шаблону**, який відрендерено
  через `render(request, ...)`. Так `{{ cart|length }}` працює в шапці на всіх
  сторінках, а не лише там, де view передав `cart`. Як «общий реквизит» у
  1С, доступний у всіх формах.
- Щоб Django про нього знав, шлях треба вписати в `settings.py`:

```python
TEMPLATES = [{
    ...
    'OPTIONS': {'context_processors': [
        ...,
        'cart.context_processors.cart',
    ]},
}]
```

Без цього рядка в шаблоні `cart` порожній, а `{{ cart|length }}` покаже `0`
без жодної помилки.
- Ім'я функції `cart` і ключ `'cart'` збігаються з іменем модуля — це
  нормально: імпортується клас `Cart` (з великої літери).

**Важно:** `Cart(request)` при створенні кладе в сесію порожній `{}`, якщо
кошика ще немає (9). Через context processor це відбувається **для
кожного відвідувача на кожній сторінці**, тож сесія створюється й cookie
видається навіть тим, хто нічого не додав. Для магазину це нормально;
для сайту з великою кількістю ботів це зайві записи в базі сесій.

У практиці файл `cart/context_processors.py` і запис у `settings.py` уже є
(з розділу 6.3). Шаблон `base.html` використовує `{{ cart|length }}`.

## 13. `Order` зв'язується з `Customer`

Скриншот 20:44. У `Customer` дописано `__str__` з поштою, а `Order`
починається з посилання на покупця:

```python
def __str__(self):
    return f'{self.first_name} {self.last_name} ({self.email})'


class Order(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE,
                                 verbose_name="Customer Profile")   # підказка PyCharm, ще не прийнята
```

- **`ForeignKey(Customer)`** — у покупця багато замовлень, у замовлення один
  покупець. Як реквізит «Контрагент» у документі «Заказ покупателя».
- **`on_delete=CASCADE`** — видалили покупця → зникли всі його замовлення.
  **Важно:** для історії продажів це небезпечно (звіти «втрачають» минуле);
  у реальному магазині ставлять `PROTECT` або `SET_NULL`. Лишаємо як у
  викладача.
- `__str__` тепер `Ihor M (i@x.com)` — так покупця видно в списку
  замовлень і в випадаючих списках адмінки.

**Що довелося переробити в практиці**, бо `Order` більше не зберігає ім'я
й пошту рядками:

| Було | Стало |
|---|---|
| `Order.customer_name`, `Order.email` | `Order.customer` (FK) |
| `create_order(cart, name, email)` | `create_order(cart, customer_data, user=None)` |
| у формі 2 поля | `CustomerForm` (ModelForm): ім'я, прізвище, email, телефон, адреса, місто |

Правила в `create_order` (усе в `transaction.atomic`):
- гість → створюється новий `Customer` без `user`;
- залогінений → `update_or_create(user=user)`: профіль **один** на
  користувача (`OneToOneField`), повторне замовлення його оновлює, а не
  дублює;
- помилка форми (напр. неправильний email) → замовлення не створюється,
  форма показується знову з підказками.

**Важно:** покупця створюємо **всередині** `create_order`, а не у view до
нього. Інакше при «не вистачило товару» відкат скасував би замовлення, а
покупець лишився б у базі «сиротою».

Міграції `orders` перестворено (база ще навчальна); у «живій» базі була б
`0002` з міграцією даних. Нові тести: профіль залогіненого
перевикористовується (1 `Customer`, 2 `Order`), неправильна форма не
створює замовлення. **14 тестів, `OK`.**

### 13.1. Статуси замовлення і `SET_NULL`

Скриншот 20:45, `Order` у викладача:

```python
class Order(models.Model):
    STATUS_CHOICES = (
        ('created', 'Created'),
        ('paid', 'Paid'),
        ('shipped', 'Shipped'),
        ('completed', 'Completed'),
        ('canceled', 'Canceled'),
    )

    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, verbose_name="Customer")
```

- **`STATUS_CHOICES`** — кортеж пар «значення в базі → підпис». У базі
  лежить `'paid'`, у адмінці й шаблоні (`get_status_display`) — `Paid`.
  Старіший стиль, ніж `TextChoices` з 2.5: те саме, але без класу.
  Статуси: створено → оплачено → відправлено → виконано / скасовано
  (на відміну від мого першого списку з 4 статусів додано `completed`).
- **`on_delete=SET_NULL`** замість `CASCADE` (13): видалили покупця — замовлення
  **лишається**, у нього `customer = NULL`. Історія продажів збережена.
  Це рішення, до якого ми дійшли в 13.

**Важно (відтворено):** рядок на екрані **ще не робочий**. `SET_NULL`
вимагає, щоб поле допускало `NULL`, а `null=True` немає:

```
orders.Order.customer: (fields.E320) Field specifies on_delete=SET_NULL,
but cannot be null.
HINT: Set null=True argument on the field, or change the on_delete rule.
```

Це помилка перевірки (`check`/`makemigrations`), а не запуску сайту.
Виправлення: `null=True, blank=True` (`blank` — щоб у адмінці можна було
лишити порожнім).

**Нова міграція (а не переробка першої).** База вже має застосований
`0001`, тому зміни моделі — це `0002`:

```
makemigrations orders
  0002_alter_order_customer_alter_order_status.py
    ~ Alter field customer on order
    ~ Alter field status on order
migrate → Applying orders.0002_... OK
```

У файлі дві `AlterField`: `customer` (`null=True`, `SET_NULL`) і `status`
(`choices` + `default='created'`). Так і треба: застосовані міграції не
правлять, а додають нові (розділ 7.2).

**Важно:** значення статусу змінилось (`'new'` → `'created'`), але
міграція `AlterField` лише міняє опис поля. Рядки в базі зі старим `'new'`
вона **не перепише**. Тут замовлень ще немає; у живій базі знадобилась би
міграція даних (`RunPython`).

У практиці `Order` приведено до цього вигляду, **14 тестів, `OK`**.

### 13.2. Контакти всередині `Order`

Скриншот 20:46. Викладач виправив `customer` і почав дописувати в `Order`
власні поля:

```python
customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, verbose_name="Customer",
                             null=True, blank=True, related_name='customer')

first_name = models.CharField(verbose_name="First Name", max_length=50)
last_name  = models.CharField(verbose_name="Last Name",  max_length=50)
email      = models.EmailField(verbose_name="Email",     max_length=50)
phone      = models.CharField(verbose_name="Phone",      max_length=20)
address    = models.CharField(verbose_name="Address",    max_length=100)
# далі, імовірно, city
```

- **`null=True, blank=True`** додано — помилка `fields.E320` з 13.1 зникла,
  підтвердилось.
- **Навіщо копія контактів, якщо є `customer`?** Це **знімок**, як
  `OrderItem.price` (2.4). Покупець може змінити адресу чи бути видалений
  (`SET_NULL`), а в замовленні лишається, **куди і кому саме** воно було
  оформлене. Для доставки й звітів потрібні дані *на момент замовлення*.
- Дублювання даних навмисне (денормалізація): трохи місця в обмін на
  правдиву історію.
- **`related_name='customer'`** — **Важно:** це дивна назва. Зворотний
  доступ від покупця до його замовлень буде `customer.customer.all()`, що
  читається погано; зазвичай `related_name='orders'`. Працює, але плутає.

**Міграція `0003`.** Нові обов'язкові поля в таблиці, де вже можуть бути
рядки, — Django питає, що писати в старі рядки:

```
It is impossible to add a non-nullable field 'address' to order without
specifying a default...
 1) Provide a one-off default now
 2) Quit and manually define a default value in models.py
```

Вибір `1` і значення `''` дали `0003_order_address_order_city_...py`:
`AddField(... default='', preserve_default=False)`. `preserve_default=False`
— значення `''` використано **лише для вже існуючих рядків**, у самій моделі
дефолту не лишається.

У практиці: поля додано (включно з `city`, якого на екрані ще немає),
`create_order` копіює дані покупця в замовлення. Новий тест: після видалення
покупця замовлення лишається з `customer = None`, але з прізвищем і
телефоном. **15 тестів, `OK`.**

### 13.3. `Order`: дати, `status`, `paid`, `Meta`

Скриншот 20:48, модель майже готова:

```python
city       = models.CharField(verbose_name="City", max_length=50)
created_at = models.DateTimeField(verbose_name="Created at", auto_now_add=True)
updated_at = models.DateTimeField(verbose_name="Updated at", auto_now=True)
status     = models.CharField(verbose_name="Status", choices=STATUS_CHOICES, max_length=20)
paid       = models.BooleanField(verbose_name="Paid", default=False)

class Meta:
    ordering = ['-created_at']
    verbose_name = "Замовлення"
    verbose_name_plural = "Замовлення"

def __str__(self):
    return f'Замовлення №{self.id}'

def       # викладач починає наступний метод
```

- `city` підтвердився (я додавав його наперед у 13.2).
- **`created_at` / `updated_at`** — як у `Product` (6.8): час створення і час
  останньої зміни.
- **Два способи позначити «оплачено»:** статус `'paid'` у `status` **і**
  прапорець `paid`. Це дублювання: їх легко розсинхронізувати («статус
  shipped, paid=False»). Прапорець зручний для швидких фільтрів
  (`filter(paid=True)`), статус — для етапу обробки.
- **`status` без `default`** у викладача: у формі обирати доведеться завжди,
  а `Order.objects.create(...)` без статусу збереже порожній рядок. У практиці
  залишено `default='created'`.
- Стара назва `Order #1` змінена на `Замовлення №1`, `Meta.ordering` — нові
  першими.
- Нижче в нього `def` — найімовірніше `get_total_cost()`, сума по
  позиціях.

**Міграція `0004`.** `updated_at` — нове поле з `auto_now`, для вже наявних
рядків Django просить значення: вибір `1`, `timezone.now` (час «зараз»
для всіх старих). Також змінилась довжина `status` (10 → 20) і додано `paid`.
Червоні помилки (4) у правому верхньому куті в редакторі викладача —
імовірно, ще не існуючий клас `OrderItem`, який `Order` використовуватиме.

У практиці: поля та `Meta` приведено, **15 тестів, `OK`**. Моя
`total()` у `Order` — аналог його майбутнього методу суми.

### 13.4. `get_global_cost` і `OrderItem`

Скриншот 20:50:

```python
class Order(models.Model):
    ...
    def get_global_cost(self):
        return sum(item.get_cost() for item in self.items.all())


class OrderItem(models.Model):
    order    = models.ForeignKey(Order, on_delete=models.CASCADE,
                                 verbose_name="Order", related_name='items')
    product  = models.ForeignKey(Product, on_delete=models.PROTECT,
                                 verbose_name="Product", related_name='order_items')
    price    = models.DecimalField(verbose_name="Price", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(verbose_name="Quantity", default=1)

    class Meta:
        verbose_name = ...      # дописує
```

- **`self.items.all()`** — `items` це `related_name` з `OrderItem.order`:
  усі рядки цього замовлення. Табличну частину документа в 1С читаємо
  як `Документ.Товары`, тут це `order.items`.
- **`get_global_cost`** — сума вартості всіх позицій. **Важно:** назва
  нетипова (зазвичай `get_total_cost`); це перекладена «загальна» вартість.
  У практиці я взяв його назву, щоб збігалось.
- **`get_cost()` ще не існує** — IDE підкреслює (`1` помилка). Далі
  він додасть у `OrderItem`: `return self.price * self.quantity`.
- **`on_delete`:** `order` → `CASCADE` (видалили замовлення — зникли його
  рядки); `product` → `PROTECT` (товар, що є в замовленнях, **видалити не
  можна**). Це правильно: інакше історія продажів «втратила» б товар.
  Разом з `Product.category CASCADE` (6.6) вийде ланцюжок: видалити
  категорію з проданим товаром теж не вдасться (`ProtectedError`).
- **`price` в позиції** — знімок ціни (2.4); `quantity` за замовчуванням 1.

У практиці: `Order.get_global_cost()`, `OrderItem.get_cost()`, `verbose_name`,
`quantity default=1`, `Meta`; шаблон `order_detail.html` і тести переведено
на нові назви. Міграція `0005` (лише `AlterField`, дані не чіпає).
**15 тестів, `OK`.**

### 13.5. `OrderItem`: `Meta`, `__str__`, `get_cost`

Скриншот 20:50 (другий кадр):

```python
class Meta:
    verbose_name = "Елемент замовлення"
    verbose_name_plural = "Елементи замовлення"

def __str__(self):
    return f'Товар №{self.product.id} у замовленні №{self.order_id}'

def get_cost(self):
    return self.price * self.quantity
```

- **`get_cost()`** додано, як і передбачалось (13.4): вартість одного
  рядка = ціна × кількість. Червона помилка в `get_global_cost` зникла.
  PyCharm показує `1 usage` — метод уже викликається з `Order`.
- **`self.order_id`** — це поле-«хвостик» зовнішнього ключа: число, що лежить
  у колонці `order_id` без запиту в базу. **`self.product.id`** — інакше:
  `self.product` **завантажує товар** окремим запитом.

**Важно:** у `__str__` через `self.product.id` на кожен рядок списку в
адмінці піде зайвий запит (проблема N+1 з уроку 17). Дешевше
`self.product_id` — той самий номер, але без запиту. У викладача цього не
помітно на двох-трьох записах, на сотнях помітно.

У практиці: `Meta` і `__str__` приведено, тест `test_order_item_str`
перевіряє рядок і `get_cost()` (2 × 199,99 = `399.98`). Міграція `0006`
(лише зміна `options`). **16 тестів, `OK`.**

## 14. Форма оформлення замовлення `OrderCreateForm`

Скриншот 20:53, `orders/forms.py`:

```python
from django import forms
from .models import Order


class OrderCreateForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['first_name', 'customer_phone', 'customer_address', 'customer_email']
```

- **`ModelForm`** будує форму з полів моделі: тип поля, `max_length`,
  `verbose_name`, обов'язковість — усе береться з `Order`. Не треба
  описувати кожне поле вдруге.
- **`Meta.fields`** — які поля показати. Решту (статус, `paid`, дати,
  `customer`) покупець не заповнює.
- Ця форма стає тією, що покупець бачить на сторінці «Оформити замовлення».

**Важно (відтворено):** у списку `fields` чотири імені, три з них у моделі
`Order` **не існують**: поля називаються `phone`, `address`, `email` (13.2), а не
`customer_phone`, `customer_address`, `customer_email`. Django відразу при
імпорті файлу видасть:

```
FieldError: Unknown field(s) (customer_phone, customer_address, customer_email)
specified for Order
```

Це видно вже при запуску сервера (помилка під час завантаження `forms.py`).
Курсор у нього стоїть після `'first_name',` — схоже, список ще
редагується. Імена мають збігатись із полями моделі: `first_name`,
`last_name`, `email`, `phone`, `address`, `city`.

У практиці `CustomerForm` (з 13) **замінено на `OrderCreateForm`** на моделі
`Order` із правильними полями; `checkout` працює через неї, дані з
`cleaned_data` ті самі. **16 тестів, `OK`.**

### 14.1. View `order_create` (початок)

Скриншот 20:57, `orders/views.py`:

```python
from django.shortcuts import render, redirect
from .models import OrderItem, Customer
from .forms import OrderCreateForm
from cart.cart import Cart


def order_create(request):
    cart = Cart(request)
    if len(cart) == 0:
        return redirect('cart:cart_detail')
    if request.method == 'POST':
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            if request.user.is_authenticated:
                customer, _ = Customer.objects.get_or_create(user=request.user)
```

- **`len(cart) == 0` → `redirect`** — оформляти нічого, повертаємо на сторінку
  кошика. Захист від порожнього замовлення (у мене те саме — `EmptyCartError`).
- **`form.save(commit=False)`** — створює об'єкт `Order` з даних форми, але
  **ще не пише в базу**: дає змогу дописати поля (`customer`) і вже тоді
  `order.save()`.
- **`get_or_create(user=request.user)`** — для залогіненого взяти його
  профіль `Customer` або створити. Повертає пару `(об'єкт, створено_чи_ні)`;
  `_` — друга частина, що нам не потрібна.
- Підкреслення в IDE (`2` попередження) — імпорти поки не використані
  (`OrderItem`, рядок `customer` не дописано до кінця).

**Важно:** `get_or_create(user=...)` без `defaults` створює профіль із
**порожніми** ім'ям, поштою, телефоном (`CharField` без значення зберігає
`''`). Дані з форми в профіль самі не потраплять, тому його, імовірно,
далі заповнять з `form.cleaned_data`. Мій `create_order` одразу робить
`update_or_create(user=user, defaults=customer_data)`, тож профіль
залогіненого покупця завжди з даними.

**Важно:** у нього після `form.save` ще ні `transaction.atomic`, ні
перевірки залишку. Якщо упаде створення рядка замовлення, `Order` вже
записаний, а рядків немає. У моїй практиці це все в одній транзакції
(розділ 3.2).

У практиці відповідник — `checkout` + `create_order`; функціонал той самий,
змін не потрібно.

### 14.2. `order_create`: профіль покупця і рядки замовлення

Скриншот 20:59, view дописано:

```python
order = form.save(commit=False)
if request.user.is_authenticated:
    customer, _ = Customer.objects.get_or_create(
        user=request.user,
        defaults={
            'first_name': order.first_name,
            'last_name': order.last_name,
            'email': order.email,
            'phone': order.phone,
            'address': order.address,
            'city': order.city,
        },
    )
    order.customer = customer
order.save()

for item in cart:
    OrderItem.objects.create(
        order=order,
        product=item['product'],
        price=item['price'],
        quantity=item['quantity'],
    )
```

- **`defaults={...}`** у `get_or_create` — те значення, з якими профіль
  **створюється**, якщо його ще не було. Це виправляє порожній профіль,
  про який я попереджав у 14.1: тепер він заповнюється даними форми.
- **`defaults` працюють лише при створенні.** Якщо профіль уже існував,
  Django його **не змінює**: покупець змінив адресу — профіль лишиться зі
  старою (а в самому замовленні адреса нова). Для оновлення був би
  `update_or_create`.
- **Гість** (`is_authenticated == False`): профіль **не створюється**,
  `order.customer` лишається `NULL` (`null=True` з 13.1). Вся контактна
  інформація — у самому замовленні (13.2). Звідси ясно, навіщо вона там
  продубльована.
- **`for item in cart`** — той самий `__iter__` (9.4): `item['product']`,
  `item['price']` (знімок, `Decimal`), `item['quantity']`; для кожного
  створюється `OrderItem`.
- Порядок: спочатку `order.save()` (потрібен `id`), потім рядки, які на
  нього посилаються.

**Важно:** `order.customer = customer` стоїть усередині `if`, а
`order.save()` — після нього, на рівні `if`/`else` загального. Якщо відступи
зрозуміти неправильно, гість не збереже замовлення, тому дивіться саме на
відступ рядка 28.

У практиці `create_order` приведено до цієї схеми: гість → `customer=None`,
залогінений → `get_or_create(user, defaults=…)`. Було інакше (гість
отримував власний `Customer`, залогінений — `update_or_create`). Тести
оновлено; **16 тестів, `OK`**.

### 14.3. `order_create`: готово, форма з підстановкою

Скриншот 21:03:

```python
    for item in cart:
        OrderItem.objects.create(order=order, product=item['product'],
                                 price=item['price'], quantity=item['quantity'])
    cart.clear()
    return render(request, 'orders/created.html', {'order': order})
else:
    initial_data = {}
    if request.user.is_authenticated and hasattr(request.user, 'customer_profile'):
        c = request.user.customer_profile
        initial_data = {
            'first_name': c.first_name, 'last_name': c.last_name,
            'email': c.email, 'phone': c.phone,
            'address': c.address, 'city': c.city,
        }
    form = OrderCreateForm(initial=initial_data)
return render(request, 'orders/created.html', {'form': form})   # рядок ще правиться
```

- **`cart.clear()`** — після створення всіх рядків кошик видаляється із
  сесії (9: `del session[...]`).
- **Підстановка (`initial`)**: якщо користувач увійшов і в нього є профіль,
  форма **відкривається заповненою** його даними. Не треба щоразу вводити
  адресу.
- **`hasattr(request.user, 'customer_profile')`** — захист: зворотний
  зв'язок `OneToOne` кидає `RelatedObjectDoesNotExist`, якщо профілю немає;
  `hasattr` перетворює це на `False` (виняток успадковує `AttributeError`).
- **`initial` ≠ `data`:** `initial` лише підставляє початкові значення, а
  не робить форму «заповненою й перевіреною» (`is_valid()` без даних
  `False`).

**Важно (на екрані):**
1. **Після успішного замовлення він показує сторінку через `render`, а не
   `redirect`.** Тоді адреса в браузері лишається `.../create/`, і F5
   надішле POST ще раз — створиться **друге замовлення** (кошик уже порожній,
   тож `len(cart) == 0` → редирект; це рятує, але лише тому, що кошик
   очищено). Правильний шаблон — **POST → redirect → GET** (у моїй практиці
   `redirect('order_detail')`).
2. **Останній рядок** відображає ту саму `orders/created.html` для форми та
   для підтвердження. Імовірно, для форми буде окремий шаблон
   (`create.html`); 6 червоних помилок у кутку — ще не існують шаблони.

У практиці: форма підставляє дані профілю залогіненого, тест
`test_checkout_form_prefilled_from_profile` (гість адреси не бачить,
залогінений бачить). **17 тестів, `OK`.**

## 15. Адмінка замовлень

Скриншот 21:04, `orders/admin.py`:

```python
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ('product',)
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'email', 'phone', 'city')
    search_fields = ('first_name', 'last_name', 'email', 'phone')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('customer', 'items', 'total')
    list_filter = ('customer',)
```

- **`TabularInline`** — рядки `OrderItem` показуються **таблицею всередині
  замовлення**, як табличної частини документа в 1С; редагувати їх можна
  без переходу на іншу сторінку. `extra = 0` — не додавати порожніх рядків.
- **`raw_id_fields = ('product',)`** — замість випадаючого списку з усіма
  товарами в рядку лежить числове поле «id товару» і лупа для пошуку.
  Потрібно, коли товарів тисячі: інакше кожен рядок вантажив би весь
  каталог.
- **`list_filter = ('customer',)`** — фільтр за покупцем праворуч.
- Інлайн ще **не підключений**: в `OrderAdmin` немає `inlines = [...]`.

**Важно (відтворено):** `list_display = ('customer', 'items', 'total')`
**не пройде перевірку**, обидва імені хибні:

```
admin.E109 The value of 'list_display[1]' must not be a many-to-many field or a reverse foreign key.
admin.E108 The value of 'list_display[2]' refers to 'total', which is not a callable
or attribute of 'OrderAdmin', or an attribute, method, or field on 'orders.Order'.
```

- `items` — зворотний зв'язок (`related_name` з `OrderItem`), у колонку його
  поставити не можна;
- `total` — такого методу в моделі немає (є `get_global_cost`).
Імовірно, далі він допише методи `items()` і `total()` прямо в `OrderAdmin`.
Інакше сервер не стартує (помилки `check`).

У практиці так і зроблено: у `OrderAdmin` методи з `@admin.display`:

```python
@admin.display(description='Позицій')
def items(self, obj): return len(obj.items.all())

@admin.display(description='Сума, грн')
def total(self, obj): return obj.get_global_cost()
```

і `get_queryset` із `prefetch_related('items')`: без нього кожен рядок
списку зробив би по два запити (N+1, урок 17). Додатково — колонки
`status`, `paid`, фільтри за ними, `inlines = [OrderItemInline]`.
`check` без помилок, **17 тестів, `OK`**.

## 16. `orders/urls.py`

Скриншот 21:06:

```python
from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('create/', views.cart_deta..., name='cart_detail'),   # пишеться
]
```

- **`app_name = 'orders'`** — простір імен, як у `catalog:` і `cart:`.
  Адреса будуються як `{% url 'orders:order_create' %}`.
- **`'create/'`** під префіксом `orders/` дає `/orders/create/` — сторінка
  оформлення.

**Важно:** у нього рядок скопійований з `cart/urls.py` і ще не
виправлений: `views.cart_deta...` і `name='cart_detail'`. Для замовлень має
бути `views.order_create` і `name='order_create'`. Якщо лишити так, `/orders/create/`
покаже кошик, а кнопка «Оформити» ніколи не потрапить у форму замовлення (і
`'orders:order_create'` не знайдеться — `NoReverseMatch`).

У практиці вирівняно під його іменування: view `checkout` → `order_create`,
шаблон `checkout.html` → `create.html`, у `cart.html` посилання
`{% url 'orders:order_create' %}`, редирект на `orders:order_detail`.
**17 тестів, `OK`.**

## 17. Сигнали: списання залишку

Скриншот 21:13. У терміналі в нього:

```
python manage.py migrate
  Applying orders.0002_order_orderitem... OK
```

Тобто в нього `orders/0001` був (лише `Customer`), а `Order` і `OrderItem`
лягли в `0002_order_orderitem`. У мене міграцій більше (0001–0006), бо
модель правилась по кроках (13.1–13.5).

Новий файл `catalog/signals.py`:

```python
from django.db.models.signals import post_save
from django.dispatch import receiver
from orders.models import OrderItem


@receiver(post_save, sender=OrderItem)
...     # недописано
```

- **Сигнал** — «підписка на подію»: коли в системі щось сталося (збережено
  об'єкт), Django викликає вашу функцію. Як «ПриЗаписи» / підписка на подію в
  1С.
- **`post_save`** — після `save()` моделі. **`sender=OrderItem`** —
  реагувати лише на рядки замовлення.
- Функція отримує `instance` (збережений об'єкт), `created` (`True`, якщо
  запис **новий**) і `**kwargs`. Імовірна мета — зменшити `Product.stock` на
  кількість у рядку.

Як виглядає у практиці:

```python
@receiver(post_save, sender=OrderItem)
def decrease_stock(sender, instance, created, **kwargs):
    if created:
        Product.objects.filter(pk=instance.product_id).update(
            stock=F('stock') - instance.quantity)
```

- **`if created`** — обов'язково. Без нього *кожне* повторне `save()` рядка
  (змінили кількість в адмінці) знімало б залишок ще раз.
- **`F('stock') - n`** — віднімання в самій базі, без гонки двох покупців.
- Списання тепер **не залежить від того, звідки створено рядок**: з сайту, з
  адмінки, зі скрипта.

**Важно (перевірено):** сам файл `signals.py` нічого не робить, поки його
не **імпортовано**. Реєстрація — в `catalog/apps.py`:

```python
class CatalogConfig(AppConfig):
    name = 'catalog'

    def ready(self):
        from . import signals
```

Без `ready()` помилки нема, сигнал просто мовчить. Прогін без нього:
`AssertionError: 5 != 3` (залишок не зменшився), 2 тести падали; з `ready()` —
**18 тестів, `OK`**.

Ще дві тонкості:
1. **Подвійне списання.** Раніше залишок зменшувався у `create_order`. Коли
   з'являється сигнал, старе місце треба **прибрати**, інакше буде мінус
   `2 × кількість`. У практиці я прибрав; перевірка «вистачає?» лишилась.
2. **Залежність у коло.** `catalog/signals.py` імпортує `orders.models`, а
   `orders.models` імпортує `catalog.models`. Працює, бо імпорт відбувається
   у `ready()`, коли всі моделі вже завантажені; на верхньому рівні було б
   `ImportError`.

### 17.1. Сигнал викладача: `reduce_product_stock`

Скриншот 21:16:

```python
@receiver(post_save, sender=OrderItem)
def reduce_product_stock(sender, instance, created, **kwargs):
    """Signal for working with product stock"""
    if created:
        product = instance.product
        if product.stock >= instance.quantity:
            product.stock -= instance.quantity
        else:
            product.stock = 0
        product.save(update_fields=['stock'])
```

- `if created` — так, як я радив у 17: лише для нових рядків.
- **`update_fields=['stock']`** — у `UPDATE` піде **одне** поле, а не весь
  товар: швидше й не затирає чужі зміни інших полів.
- **`else: stock = 0`** — якщо замовили більше, ніж є, залишок стає 0, а
  замовлення **проходить без помилки**.

**Важно (відтворено, у транзакції з відкатом):**

```
його код, 2 замовлення по 1 шт із 5     -> залишок: 4   (має бути 3)
його код, замовлення 5 шт при залишку 2 -> залишок: 0, помилки немає
F('stock') - 1, 2 замовлення по 1 шт    -> залишок: 3
```

1. **«Втрачене оновлення».** `instance.product` — об'єкт, **завантажений
   раніше** (наприклад, із кошика). Його `stock` у пам'яті міг застаріти:
   читаємо 5, віднімаємо 1, записуємо 4 — навіть якщо за цей час інший
   покупець уже зменшив до 4. У магазині з двома одночасними замовленнями
   залишок «повертається назад». `F('stock') - n` рахує в самій базі й цього
   не має.
2. **Тихий перепродаж.** 5 шт замовлено, а було 2: залишок 0, покупець
   отримав підтвердження на товар, якого немає. Мій варіант перевіряє
   наявність до створення рядка (`OutOfStockError`), а обмеження
   `CHECK (stock >= 0)` у базі не пустить від'ємне значення.

У практиці лишено варіант з `F()` (див. 17). Вибір викладача простіше
читати, але він ненадійний при одночасних замовленнях; для навчального
сайту з одним користувачем різниці не видно.

**Важно:** щоб сигнал працював, у викладача ще має з'явитись `ready()` в
`catalog/apps.py` (17). Без нього залишок не зменшиться, помилки не буде.

### 17.2. Сигнал `create_customer_profile` (orders/signals.py)

Скриншот 21:18, новий файл у додатку `orders`:

```python
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from .models import Customer


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_customer_profile(sender, instance, created, **kwargs):
    """Signal receiver to create customer profile."""
    if created:
        Customer.objects.create(user=instance)
```

- **Подія — створення користувача** (`sender=settings.AUTH_USER_MODEL`):
  реєстрація, `createsuperuser`, `create_user` в адмінці. Тоді автоматично
  з'являється пов'язаний `Customer`. Як «автоматично створити картку
  контрагента при створенні користувача» в 1С.
- **`if created`** — лише для нового користувача. Звичайне `user.save()` (зміна
  пароля, входу) профіль повторно не створює (інакше `IntegrityError`: `user` в
  `Customer` унікальний).
- Підказка PyCharm на екрані: `Customer.objects.create(user=instance)` —
  решта полів не передається, вони `''`.

**Важно (три наслідки, перевірені в практиці):**

1. **Профіль створюється порожнім.** `first_name`, `phone`, `address` — `''`.
2. **Сигнал ламає `get_or_create(user, defaults={...})` з 14.2.** Профіль
   уже існує, тож `defaults` **ігноруються**, і дані форми в нього ніколи не
   потраплять. Тест падав: `city` лишалось порожнім. У практиці `create_order`
   дописує: якщо в профілі порожнє ім'я — заповнити з форми.
3. **Прямий `Customer.objects.create(user=user, ...)` тепер падає:**
   `IntegrityError: UNIQUE constraint failed: orders_customer.user_id` — профіль
   вже є. Тести перероблено на `user.customer_profile` + `update`.

Існуючі користувачі (створені до сигналу) профілю не мають: сигнал
спрацьовує лише при створенні. Для них лишається `get_or_create` у view.

**Реєстрація:** як і в 17, `orders/apps.py` має `ready()` з
`from . import signals`; без цього профіль не створюється, помилки немає.

У практиці: `orders/signals.py`, `OrdersConfig.ready()`, виправлення
`create_order`, новий тест (профіль створюється один раз і не дублюється
при `user.save()`). **19 тестів, `OK`.**

### 17.3. Реєстрація сигналів: `catalog/apps.py`

Скриншот 21:21, у викладача:

```python
class CatalogConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'catalog'

    def ready(self):
        import catalog.signals
```

- **`ready()`** Django викликає один раз, коли всі додатки й моделі
  завантажено. Імпорт `catalog.signals` виконує декоратори `@receiver`, і
  функції підписуються на події (17).
- **`default_auto_field = BigAutoField`** — тип первинного ключа за
  замовчуванням (`id` — 64-бітне число); `startapp` пише його сам.
- Жовте попередження в IDE (`1`) — «імпорт не використовується». Це
  навмисний імпорт заради побічного ефекту; його позначають
  `# noqa: F401` (у практиці так).
- Те саме треба зробити в `orders/apps.py` (`import orders.signals`) — він
  далі, імовірно, копіює цей блок. Якщо забути, профіль `Customer` не
  створюватиметься, і помилки не буде.

У практиці це вже є в обох додатках (`from . import signals`).

## 18. Перевірка вручну в `manage.py shell`

Скриншот 21:24: викладач відкрив Python-консоль проєкту й імпортує:

```python
>>> from django.contrib.auth import get_user_model
>>> from catalog.models import Category, Product
>>> from orders.models import Order, OrderItem, Customer
>>> User = get_user_model()
>>> test_user, created = User.objects.get_or_create(...)   # пишеться
```

- **`manage.py shell`** — інтерактивний Python з уже підключеним Django:
  можна створювати об'єкти й одразу бачити результат. Як «Консоль запросов»
  в 1С. Перевіряють усе, що зробили за урок: сигнали, залишки, суми.
- **`get_user_model()`** замість `from django.contrib.auth.models import User`
  — так само, як `settings.AUTH_USER_MODEL` (13).
- **`get_or_create`** повертає пару `(об'єкт, created)`: `True`, якщо щойно
  створено; повторний виклик поверне `False`.

Той самий сценарій у практиці (усередині транзакції з відкатом, щоб не
лишати сміття). Результат — те, що очікувати й у викладача:

```
user: testuser | created: True
profile: <Customer:   ()> | first_name = ''          ← сигнал 17.2 створив порожній профіль
Customer.objects.count(): 1                           ← рівно один, не два
product: Test product (T-1) | stock: 10
order: Замовлення №2 | status: created | paid: False
item: Товар №11 у замовленні №2
stock after item: 7                                   ← сигнал 17: 10 − 3
item.get_cost(): 300.00 | order.get_global_cost(): 300.00
customer orders: [<Order: Замовлення №2>]            ← related_name='customer'
```

Як читати:
- `<Customer:   ()>` — `__str__` порожнього профілю: ім'я, прізвище й пошта
  порожні, лишились пробіли й дужки. Видно, що профіль **є, але порожній**.
- `status: created`, `paid: False` — значення за замовчуванням (13.3).
- `stock after item: 7` — залишок зменшив сигнал, а не код створення
  рядка: у шеллі ніякого `create_order` немає, тож це доказ, що сигнал
  працює для будь-якого `OrderItem.objects.create(...)`.
- `test_user.customer_profile.customer.all()` — замовлення покупця;
  `related_name='customer'` (13.2) робить цей запис незграбним.

**Важно:** якщо в нього `customer_profile` дасть `RelatedObjectDoesNotExist`,
сигнал `create_customer_profile` не підключено (`ready()` в
`orders/apps.py`, 17.3); якщо `stock` не змінився — не підключено
`catalog/apps.py`.

### 18.1. Помилки в консолі — це не помилки проєкту

Скриншот 21:36: у терміналі викладача підряд три помилки:

```
IndentationError: unexpected indent
NameError: name 'initial_stock' is not defined
IndentationError: expected an indented block after 'if' statement on line 1
```

Причина всіх трьох — **спосіб набору в консолі**, а не код:

1. **`unexpected indent`** — у консоль вставили рядок із відступом
   (`    print(...)`) як окрему команду. Консоль будує блок лише після
   рядка, що закінчується `:`.
2. **`NameError: initial_stock`** — рядок, який її створює, не виконався
   (перша помилка його «з'їла»), а наступний уже посилається на неї. Одна
   помилка тягне за собою іншу.
3. **`expected an indented block`** — після `if product:` наступний рядок
   `product = ...` **без відступу**. Усередині блоку відступ (4 пробіли)
   обов'язковий, а блок у консолі закінчують **порожнім рядком** (Enter
   двічі): з'являється `...` — це продовження блоку.

Нарешті, правильно (на екрані видно `...` на кожному рядку):

```python
>>> if product:
...     initial_stock = product.stock
...     print(f"Product: {product.name} | Stock: {initial_stock} pt. | Price: {product.price} UAH")
...     order = Order.objects.create(customer=test_user.customer_profile,
...         first_name="Ivan", last_name="Franko", email='buyer@example.com',
...         phone='+380507913215', address='Shevchenko, 1', )
...
```

- `Order.objects.create(...)` без `city`: **помилки не буде**, бо
  `CharField` без значення зберігає `''`. У формі (`OrderCreateForm`) поле
  було б обов'язковим.
- `customer=test_user.customer_profile` — профіль створив сигнал (17.2).

**Як не мучитись у консолі:**
- вставляти код по одному блоку й завершувати блок порожнім рядком;
- або писати сценарій у файл `check.py` і запускати
  `python manage.py shell < check.py` (відступи не ламаються);
- або одноразово: `python manage.py shell -c "..."` (як у розділі 18).

**Важно:** сама перевірка тут не провалилась — інтерпретатор лише не
зрозумів, де кінець блоку. Результат побачимо, коли блок завершиться.

### 18.2. Сценарій перевірки одним файлом (замінено тестом, див. 18.4)

Сценарій для перевірки сигналів (створення покупця, замовлення, списання
залишку) спершу був файлом `check_order.py`; пізніше його замінено тестом
`orders/test_signals.py` (18.4). Запуск
(усередині транзакції з відкатом, щоб не засмічувати базу):

```powershell
python manage.py shell -c "exec(open('check_order.py', encoding='utf-8').read())"
```

Або як у викладача — вставити в консоль `manage.py shell`.

Результат прогону (дописано рядки з `OrderItem` і перевірками):

```
[Signal Test] Профіль покупця створено автоматично: True
Товар: Навушники Apple AirPods Pro 2 | Початковий склад: 12 шт. | Ціна: 10500.00 грн
[Signal Test] Склад після замовлення 2 шт.: 10 (було 12) -> OK
Вартість позиції: 21000.00 грн | Сума замовлення: 21000.00 грн
Замовлень у профілі покупця: 1
```

Що перевіряє кожен рядок:
- `hasattr(test_user, 'customer_profile')` → `True` — працює сигнал 17.2;
- склад `12 → 10` — працює сигнал 17.1 (підключено `ready()`);
- `21000.00` = 2 × 10500 — `get_cost` і `get_global_cost` (13.4).

**Важно (перевірено):** у вашому тексті між `print(...)` і
`order = Order.objects.create(` усередині `if product:` стоїть **порожній
рядок**. При вставці прямо в консоль порожній рядок **закриває блок**, і
наступний рядок дає `IndentationError: unexpected indent` — це та сама
помилка з 18.1. Прибрати порожній рядок усередині блоку або запускати файлом.

Обмеження сценарію: `Product.objects.first()` бере товар за `ordering`
(тобто **найновіший**, `-created_at`), а не перший за номером; у тесті
замовлення лишається в базі, якщо не відкотити (у файлі відкату нема).

### 18.3. Продовження сценарію: `AttributeError: get_total_cost`

Дописана частина (позиція замовлення, перевірка складу, сума):

```python
buy_quantity = 2
order_item = OrderItem.objects.create(order=order, product=product,
                                      price=product.price, quantity=buy_quantity)
product.refresh_from_db()
print(f"... Новий залишок: {product.stock} шт. (очікувалося: {initial_stock - buy_quantity})")
print(f"Загальна вартість замовлення №{order.id}: {order.get_total_cost()} грн")
```

**Важно (відтворено):** на останньому рядку

```
AttributeError: 'Order' object has no attribute 'get_total_cost'. Did you mean: 'get_global_cost'?
```

У моделі викладача метод називається **`get_global_cost`** (13.4), а в
сценарії — `get_total_cost` (так зазвичай називають у книгах). Усе до цього
рядка відпрацює (замовлення, позиція, списання складу), упаде лише
останній `print`. Два шляхи:

1. **виправити сценарій** — `order.get_global_cost()` (у практиці так);
2. або перейменувати метод у моделі на `get_total_cost` — але тоді
   змінюється й шаблон, і адмінка; викладач своє ім'я не змінював.

Виправлений сценарій у `check_order.py` дає:

```
[Signal Test] Профіль покупця створено автоматично: True
Товар: Навушники Apple AirPods Pro 2 | Початковий склад: 12 шт. | Ціна: 10500.00 грн
[Signal Test] Новий залишок на складі: 10 шт. (очікувалося: 10)
Загальна вартість замовлення №2: 21000.00 грн
```

Ще про вставку: у вставленому тексті перший рядок `buy_quantity = 2`
був **без відступу**, а наступні — з відступом. Так видно зламаний
відступ при копіюванні з чату; у файлі всі рядки блоку `if product:` мають
стояти з 4 пробілами, інакше `IndentationError`.

### 18.4. Як перевіряти без консолі: тести

Вставляти код у консоль незручно: відступи ламаються при копіюванні,
результат ніде не лишається, база засмічується тестовими даними. Три
способи, від найкращого:

| Спосіб | Як | Коли |
|---|---|---|
| **Тест** (`TestCase`) | `python manage.py test` | перевірка, яку треба **повторювати** після кожної зміни |
| **Команда керування** | `python manage.py seed_catalog` (файл у `management/commands/`) | заповнити базу, зробити разову дію |
| **Файл у shell** | `python manage.py shell < script.py` | швидка разова перевірка |

**Чому тест кращий:**
- працює на **окремій тестовій базі**, яка створюється й видаляється сама —
  справжні дані не чіпаються, відкат не потрібен;
- запускається однією командою або кнопкою ▶ біля класу в PyCharm;
- результат — `OK` або точний рядок, що не збігся (`AssertionError: 12 != 10`);
- лишається в проєкті: через місяць після зміни моделі видно, що зламалось.
  У 1С це «автотест / тестова база», а не «накидати в консоль».

Сценарій викладача перетворено на тест `orders/test_signals.py`:

```python
def test_profile_created_automatically(self):
    self.assertTrue(hasattr(self.user, 'customer_profile'))

def test_stock_decreases_and_order_cost(self):
    ...
    self.assertEqual(self.product.stock, 12 - buy_quantity)
    self.assertEqual(order.get_global_cost(), Decimal('21000.00'))
```

Відповідність «print → assert»: замість *дивитись очима* на
`Новий залишок: 10 (очікувалося: 10)` — `assertEqual(stock, 12 - 2)`, і
комп'ютер сам скаже, збіглось чи ні.

Запуск тільки цього файлу:

```powershell
python manage.py test orders.test_signals -v 2
```

У PyCharm: правою кнопкою на файлі `test_signals.py` → *Run 'Python tests...'*.

**Важно:** `TestCase` кожен тест виконує всередині транзакції й відкочує її,
тому створені користувач, замовлення й товар **не лишаються** в `db.sqlite3`.
Це те, чого не було в консольному сценарії. **20 тестів, `OK`.**
