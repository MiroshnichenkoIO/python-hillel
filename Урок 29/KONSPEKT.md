# Урок 29 — Кешування з Redis

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 28 — DRF: автентифікація, права, JWT

### 0.1. Що було

```
автентифікація     «хто ти?»  → request.user / AnonymousUser; помилка 401
авторизація        «що можна?» → permission_classes; помилка 403
simplejwt          JWTAuthentication, /api/token/, /api/token/refresh/, /api/token/verify/
access / refresh   access живе хвилини (ходити в API), refresh — дні (новий access без пароля)
SIMPLE_JWT         ACCESS_TOKEN_LIFETIME, REFRESH_TOKEN_LIFETIME, AUTH_HEADER_TYPES
IsOwnerOrReadOnly  свій BasePermission: читати всім, змінювати — лише власнику (has_object_permission)
owner              ForeignKey на користувача; perform_create → serializer.save(owner=request.user)
CORS               django-cors-headers: CorsMiddleware угорі, CORS_ALLOWED_ORIGINS
.http / Postman    Authorization: Bearer <access> у кожному запиті
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| JWT | payload лише закодований, **не зашифрований** — секретів не класти |
| Підпис | робиться `SECRET_KEY`; змінили ключ → усі токени недійсні |
| Сервер | токен **ніде не зберігає** — перевіряє підпис і `exp` |
| Заголовок | `Bearer`, а не `Token` чи `JWT` (якщо не змінили `AUTH_HEADER_TYPES`) |
| Права на об'єкт | `has_object_permission` працює лише через `get_object()` |
| `@action update` | ім'я `update` зайняте ViewSet-ом → своя дія `update_price` |
| CORS | це захист **браузера**, Postman і `curl` його не помічають |

### 0.3. Питання для самоперевірки

1. Чим відрізняються `401` і `403`? Хто з них «не знаю, хто ти»?
2. Навіщо два токени, чому не один вічний?
3. Можна прочитати `user_id` з JWT без `SECRET_KEY`? А змінити?
4. Чому `IsOwnerOrReadOnly` не спрацює у своєму `APIView`, якщо не
   викликати `self.check_object_permissions(request, obj)`?
5. Анонім робить `GET /api/books/` 1000 разів на хвилину. Скільки разів
   Django піде в базу? (Відповідь: **1000** — ось тема сьогоднішнього уроку.)

### 0.4. Місток до уроку 29 — «не рахувати двічі те саме»

Кожен `GET /api/books/` зараз: SQL-запит → серіалізатор → JSON. Якщо
книги не змінювались, ми 1000 разів рахуємо **одну й ту саму** відповідь.
**Кеш** — це місце, де зберігаємо готовий результат, щоб наступного разу
віддати його одразу.

```
без кешу:   запит → view → БД (50 мс) → серіалізація → відповідь
з кешем:    запит → кеш є? ── так → відповідь (1 мс)
                         └── ні  → view → БД → відповідь → покласти в кеш
```

Три слова, які сьогодні будуть усюди:

| Термін | Що означає |
|---|---|
| **hit** (влучання) | дані знайшлись у кеші — базу не чіпали |
| **miss** (промах) | у кеші немає → рахуємо і кладемо туди |
| **TTL** / `timeout` | скільки секунд запис живе; потім зникає сам |
| **інвалідація** | вручну стерти запис, коли дані змінились |

Головна складність кешу — **застарілі дані**: книгу перейменували, а кеш
ще 5 хвилин віддає стару назву. Тому завжди питаємо: «що буде, якщо
користувач побачить дані N-секундної давності?»

**Redis** — сервер «ключ → значення» **в оперативній пам'яті**:

- швидкий (усе в RAM), спільний для всіх процесів і контейнерів;
- вміє TTL з коробки: `SET key value EX 300`;
- типи значень: рядок, список, хеш (`HSET`), множина, лічильник (`INCR`);
- порт `6379`, у Docker — `docker run -d -p 6379:6379 redis`.

Рівні кешування в Django (від грубого до точного):

| Рівень | Як | Що кешує |
|---|---|---|
| весь сайт | `UpdateCacheMiddleware` + `FetchFromCacheMiddleware` | кожну сторінку цілком |
| одна в'юха | `@cache_page(60 * 15)` | відповідь конкретної адреси |
| шматок шаблону | `{% cache 500 sidebar %}` | частину HTML |
| низький рівень | `cache.get / set / delete / get_or_set` | будь-яке значення, ключ — твій |

Налаштування — словник `CACHES` у `settings.py` (як `DATABASES`):

```python
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",  # вбудований з Django 4.0
        "LOCATION": "redis://127.0.0.1:6379/1",                    # /1 — номер бази Redis
    }
}
```

Альтернатива — пакет `django-redis` (`"BACKEND": "django_redis.cache.RedisCache"`):
більше можливостей, зокрема `get_redis_connection()` — ним ми вже
користувались в уроці 23.

| Що вже знаємо | Де знадобиться сьогодні |
|---|---|
| `docker run -p 6379:6379 redis`, compose (уроки 18–19) | підняти Redis для кешу |
| Celery + Redis як брокер, `get_redis_connection`, `hset`, `pipeline` (урок 23, розд. 12) | той самий Redis, але тепер як кеш |
| `select_related` / `prefetch_related`, debug-toolbar (урок 17) | спершу прибрати зайві запити, потім кешувати |
| DRF ViewSet, пагінація, фільтри (уроки 26–27) | ключ кешу має враховувати `?page=` і `?category=` |
| JWT, `request.user` (урок 28) | не віддати одному користувачу кеш, зібраний для іншого |
| сигнали `post_save` (урок 20) | інвалідація кешу при зміні моделі |

### 0.5. Як у 1С

| Python / Django | 1С |
|---|---|
| кеш у пам'яті з TTL | загальний модуль з **повторним використанням** «на время сеанса» / «на время вызова» |
| `cache.get_or_set(key, func, 300)` | виклик функції модуля повторного використання: перший раз рахує, далі бере збережене |
| ключ кешу | параметри функції — у 1С кеш ведеться окремо для кожного набору параметрів |
| `cache.delete(key)` / `cache.clear()` | `ОбновитьПовторноИспользуемыеЗначения()` |
| Redis — спільний для всіх процесів | у 1С кеш живе в межах сеансу/сервера; спільного «між усіма» з коробки немає |
| TTL | у модуля повторного використання платформа сама скидає значення (орієнтовно ~20 хв після обчислення / кілька хвилин без звернень) |

Відмінність: у 1С не можна задати свій TTL і руками покласти довільний
ключ — платформа сама вирішує. У Django ключ, значення і час життя
задаєш ти.

### 0.6. Питання на занятті: Redis в авторизації користувачів

Redis не перевіряє паролі — це робить Django. Але він ідеально підходить
для **короткоживучих** даних входу: усе з TTL зникає саме.

| Задача | Що лежить у Redis | TTL |
|---|---|---|
| Сесії | `sessionid` → дані сесії (замість таблиці `django_session`) | `SESSION_COOKIE_AGE` |
| Logout для JWT (чорний список) | `jwt:blacklist:<jti>` → 1 | скільки токену лишилось до `exp` |
| Захист від підбору пароля | `login_fail:<username>` → лічильник (`INCR`) | 15 хв |
| Тротлінг DRF (`anon`/`user`) | історія запитів — DRF зберігає в `cache` | вікно ліміту |
| Коди 2FA / з пошти / скидання пароля | `otp:<user_id>` → `482913` | 5 хв |
| Кеш прав і профілю | `perms:<user_id>` → список прав | кілька хвилин |

**1. Сесії в Redis** — швидше за таблицю в БД, спільні для всіх контейнерів:

```python
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": "redis://127.0.0.1:6379/1",
    }
}
SESSION_ENGINE = "django.contrib.sessions.backends.cache"
# або "cached_db": читає з Redis, але дублює в БД — не губиться при перезапуску Redis
```

**2. Logout для JWT.** JWT сервер не зберігає → «відкликати» його нема як,
він живий до `exp`. Рішення — чорний список: при виході кладемо `jti`
(унікальний id токена) у Redis рівно на залишок його життя:

```python
import time

from django.core.cache import cache
from rest_framework_simplejwt.tokens import AccessToken


def blacklist_access(raw_token: str) -> None:
    token = AccessToken(raw_token)
    ttl = token["exp"] - int(time.time())
    if ttl > 0:
        cache.set(f"jwt:blacklist:{token['jti']}", 1, timeout=ttl)


def is_blacklisted(token) -> bool:
    return cache.get(f"jwt:blacklist:{token['jti']}") is not None
```

`is_blacklisted` викликають у своєму класі автентифікації (успадкувати
`JWTAuthentication`, перевизначити `get_validated_token`). Вбудований
`rest_framework_simplejwt.token_blacklist` теж є, але він пише **refresh**-токени
в **БД**, а не в Redis.

**3. Ліміт невдалих входів:**

```python
from django.core.cache import cache

MAX_FAILS = 5
BLOCK_SECONDS = 15 * 60


def register_fail(username: str) -> int:
    key = f"login_fail:{username}"
    cache.add(key, 0, timeout=BLOCK_SECONDS)  # add — лише якщо ключа ще нема
    return cache.incr(key)


def is_blocked(username: str) -> bool:
    return cache.get(f"login_fail:{username}", 0) >= MAX_FAILS
```

У Redis `INCR` атомарний — два одночасні запити не «з'їдять» одну спробу.

**Пастки:**

- `LocMemCache` (кеш за замовчуванням) живе в пам'яті **одного процесу**:
  у gunicorn з 4 воркерами буде 4 різні лічильники і 4 чорні списки.
  Для авторизації — тільки спільний кеш (Redis).
- Redis перезапустився без збереження → усі сесії/чорні списки зникли.
  Для сесій — `cached_db` або персистентність Redis (`appendonly yes`).
- Redis без пароля, відкритий назовні, — дірка: у ньому сесії
  користувачів. Порт `6379` назовні не публікувати.

| 1С | Django + Redis |
|---|---|
| список сеансів, «Завершить сеанс» | сесії в Redis, `cache.delete(...)` |
| блокування після N невдалих входів (налаштування паролів) | `login_fail:<user>` + `INCR` + TTL |

## 1. Практика: проєкт `django_redis_cache_demo`

### 1.1. Новий проєкт і застосунок `catalog` (викладач, 19:45)

Викладач створив у PyCharm новий Django-проєкт `django_redis_cache_demo`
(Python 3.11, свій `.venv`, папка `templates` — PyCharm створює її сам) і
в терміналі:

```powershell
python .\manage.py startapp catalog
```

У нас — `Урок 29/практика/django_redis_cache_demo`, venv — загальний
`D:\PY\.venv` (Django 6.1, `redis` 8.1, `django-redis` 7.0 вже стоять):

```powershell
django-admin startproject django_redis_cache_demo
cd django_redis_cache_demo
mkdir templates
python manage.py startapp catalog
```

DRF тут немає — звичайний Django з шаблонами: кешувати будемо в'юхи і
сторінки.

### 1.2. `catalog` в `INSTALLED_APPS`, перший запуск (викладач, 19:48)

```python
INSTALLED_APPS = [
    ...
    "django.contrib.staticfiles",
    "catalog",
]
```

Викладач запустив `python manage.py runserver` — стартова сторінка
Django на `http://127.0.0.1:8000/` (у логах `200`). У нього Django **5.2**
(посилання на `docs/en/5.2` у попередженні сервера), у нас 6.1 — різниця
лише в лапках: шаблон 6.x генерує `settings.py` з подвійними лапками.

### 1.3. Модель `Category` (викладач, 19:52)

```python
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name
```

(19:54) `ordering = ['name']` — сортування за замовчуванням для **кожного**
запиту `Category.objects...`; `verbose_name_plural` — інакше адмінка
напише «Categorys».

| Поле | Що означає |
|---|---|
| `unique=True` | дві категорії з однаковою назвою/slug база не пропустить (`IntegrityError`) |
| `SlugField` | «людська» частина адреси: `/catalog/noutbuky/` замість `/catalog/7/`; літери, цифри, `-`, `_` |
| `max_length=120` у slug | більше, ніж у `name` (100): транслітерація кирилиці робить рядок довшим |
| `TextField(blank=True)` | опис можна не заповнювати у формах/адмінці (в БД буде `""`, не `NULL`) |
| `auto_now_add=True` | дата ставиться **один раз** при створенні; `auto_now` — при кожному збереженні |

Чому це урок про кеш: список категорій міняється рідко, а показується
на кожній сторінці (меню) — класичний кандидат у кеш.

### 1.4. Модель `Product` (викладач, 19:54)

```python
class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Product'
        verbose_name_plural = 'Products'

    def __str__(self):
        return self.name
```

| Поле | Що означає |
|---|---|
| `on_delete=models.CASCADE` | видалили категорію → видаляються **всі** її товари (у уроці 27 було `SET_NULL`) |
| `related_name='products'` | `category.products.all()`, `Count('products')` |
| `DecimalField(10, 2)` | гроші — `Decimal`, до 99 999 999.99 |
| `PositiveIntegerField` | залишок не може бути від'ємним (перевірка на рівні БД) |
| `is_active` | «м'яке» приховування товару без видалення |

Зауваження: `name` з `unique=True` — два товари з однаковою назвою
навіть у різних категоріях створити не вийде. Для каталогу зазвичай
унікальний лише `slug`, але переносимо як у викладача.

Кінець моделі (дати, `Meta`, `__str__`) — «стандартний», скриншота не
було, відновлено за зразком `Category`. `updated_at` з `auto_now=True`
оновлюється при кожному `save()` — знадобиться, щоб бачити, коли товар
змінився (і чи кеш ще свіжий).

Міграції:

```powershell
python manage.py makemigrations   # catalog\migrations\0001_initial.py: Category, Product
python manage.py migrate
```

### 1.5. Адмінка `catalog/admin.py` (викладач, 19:59)

```python
from django.contrib import admin
from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'slug', 'created_at')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'price', 'stock', 'is_active')
    list_filter = ("category", 'is_active')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
```

Дрібниці у викладача (перенесено як є):

- `"category"` у подвійних лапках серед одинарних — працює, але PEP 8
  радить один стиль у файлі;
- між `from django...` і `from .models...` немає порожнього рядка —
  PEP 8 відділяє сторонні бібліотеки від своїх модулів;
- (20:00 дописав `prepopulated_fields` і в `ProductAdmin`.)

| Опція | Що дає |
|---|---|
| `@admin.register(Model)` | те саме, що `admin.site.register(Model, ModelAdmin)` |
| `list_display` | колонки в списку |
| `list_filter` | панель фільтрів праворуч |
| `search_fields` | рядок пошуку (`icontains` по цих полях) |
| `prepopulated_fields` | slug заповнюється сам з `name`, поки друкуєш (JS; кирилицю транслітерує) |

Адмінка тут — щоб швидко накидати категорії й товари і потім бачити,
як зміна в адмінці (не) скидає кеш.

Суперкористувач (20:00):

```powershell
python manage.py createsuperuser
```

Ім'я, email (можна порожній), пароль двічі — пароль при введенні не
відображається, це нормально.

(20:02) Викладач зайшов в `/admin/` (у логах `POST /admin/login/` → `302`
→ `GET /admin/` `200`) і відкрив `django_redis_cache_demo/urls.py` — поки
там лише стандартне `path('admin/', admin.site.urls)`.

### 1.6. Своя команда `manage.py` — папки `management/commands`

Викладач створює в `catalog` папки для власної команди (найімовірніше —
заповнити базу тестовими товарами, щоб було що кешувати):

```
catalog/
    management/
        __init__.py
        commands/
            __init__.py
            <ім'я_команди>.py   → python manage.py <ім'я_команди>
```

Правила:

- назви **точно** `management` і `commands` (множина!) — інакше Django
  команду не знайде (`Unknown command`);
- `__init__.py` в обох папках — це пакети Python;
- ім'я файла = ім'я команди;
- у файлі — клас **`Command`** (саме так) від `BaseCommand` з методом
  `handle(self, *args, **options)`; для параметрів — `add_arguments(self, parser)`.

### 1.7. Команда `seed_catalog` (викладач почав о 20:03)

Файл `catalog/management/commands/seed_catalog.py` → запуск
`python manage.py seed_catalog` («seed» — «засіяти» базу початковими даними).

У викладача на екрані лише початок, з опечаткою:

```python
from decimal import Decimal
from_django.core      # ← має бути пробіл: from django.core...
```

Далі (20:09) — категорії:

```python
from decimal import Decimal
from django.core.management.base import BaseCommand
from catalog.models import Category, Product


class Command(BaseCommand):

    def handle(self, *args, **options):
        categories_data = [
            ("Laptops", "laptops", "Portable computers"),
            ("Smartphones", "smartphones", "Mobile devices"),
            ("Monitors", "monitors", "Computer displays"),
            ("Accessories", "accessories", "Computer accessories"),
            ("Components", "components", "PC components")
        ]
        categories = {}
        for name, slug, description in categories_data:
            category, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": description,
                }
            )
            categories[slug] = category       # (20:14) було [name] — викладач виправив
        products_data = [
            ("Laptop Pro 15", "laptop-pro-15", 'laptops', "45999.00", 12),
            ("Laptop Air 14", "laptop-air-14", 'laptops', "38999.00", 8),
            ("Smartphone X", "smartphone-x", 'smartphones', "32999.00", 25),
            ("Smartphone Mini", "smartphone-mini", 'smartphones', "21999.00", 15),
            ("Monitor 27", "monitor-27", 'monitors', "11999.00", 10),
            ("Monitor UltraWide", "monitor-ultrawide", 'accessories', "899.00", 50),  # (20:19) ← див. нижче
            ("Mechanical Keyboard", "mechanical-keyboard", 'accessories', "2499.00", 30),
            ("SSD 1TB", "ssd-1tb", 'components', "3999.00", 20),
            ("RAM 32GB", "ram-32gb", 'components', "4599.00", 18),
        ]
        for name, slug, category_slug, price, stock in products_data:
            Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "category": categories[category_slug],
                    "description": f"Description for {name}",
                    "price": Decimal(price),
                    "stock": stock,
                    "is_active": True,
                }
            )
        self.stdout.write(self.style.SUCCESS("Successfully populated database with random data"))
```

(20:20) Запуск:

```powershell
python manage.py seed_catalog
# Successfully populated database with random data
```

У нас: 5 категорій, 9 товарів; повторний запуск дублів не дає
(`update_or_create` за унікальним `slug`). Напис «random data» — неточний:
дані фіксовані, не випадкові.

| Що | Навіщо |
|---|---|
| `Decimal(price)` | `price` — рядок `"45999.00"` → точне `Decimal`, без похибки `float` |
| `f"Description for {name}"` | опис генерується з назви |
| `self.stdout.write(...)` | вивід команди (у тестах його можна перехопити, `print` — ні) |
| `self.style.SUCCESS(...)` | зелений колір у терміналі; є ще `WARNING`, `ERROR`, `NOTICE` |

(20:21) Викладач знову запустив `python manage.py runserver` (порт 8000).
У нас сервер — на **8029**: `python manage.py runserver 8029`,
адмінка — `http://127.0.0.1:8029/admin/`.

### 1.8. `CACHES` — спершу LocMemCache (викладач, 20:27)

Redis у Docker підняли заздалегідь (у нас):

```powershell
docker run -d --name redis29 -p 127.0.0.1:6379:6379 redis:7-alpine
docker exec redis29 redis-cli ping   # PONG
```

`127.0.0.1:` перед портом — Redis слухає лише цей комп'ютер, ззовні
недоступний (Redis без пароля назовні — дірка).

Викладач у кінці `settings.py` почав з **кешу в пам'яті процесу**:

```python
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "django-redis-cache-demo",
        "TIMEOUT": 300,
        "OPTIONS": {
            "MAX_ENTRIES": 1000,
            "CULL_FREQUENCY": 3,
        },
    }
}
```

(20:29) Параметри:

| Параметр | Значення | Що означає |
|---|---|---|
| `TIMEOUT` | `300` | TTL за замовчуванням — 5 хв (стільки ж, якщо не вказати). `None` — вічно, `0` — одразу прострочено |
| `MAX_ENTRIES` | `1000` | максимум записів у кеші (за замовч. 300) |
| `CULL_FREQUENCY` | `3` | коли місце скінчилось — викинути **1/3** записів (за замовч. 3); `0` — очистити все |

`MAX_ENTRIES` і `CULL_FREQUENCY` діють для `locmem`, `filebased`, `db`.
**Redis їх ігнорує** — у нього своє обмеження пам'яті (`maxmemory` +
`maxmemory-policy`, напр. `allkeys-lru` — викидати найдавніше використані).
`TIMEOUT` працює для всіх бекендів.

### 1.9. Сервіс кешу `catalog/services/cache_service.py` (викладач, 20:35)

Нова папка-пакет `catalog/services/` (з `__init__.py`) — сюди виносимо
логіку, яка не є ні моделлю, ні в'юхою («сервісний шар»).

```python
from django.core.cache import cache


class CacheService:
    @staticmethod
    def set_value(key, value, timeout=300):
        cache.set(key, value, timeout)
        return True

    @staticmethod
    def get_value(key, default=None):
        return cache.get(key, default)

    @staticmethod
    def add_value(key, value, timeout=300):
        return cache.add(key, value, timeout)   # викладач дописує
```

| Метод `cache` | Що робить | Повертає |
|---|---|---|
| `cache.set(k, v, t)` | записує **завжди** (перезаписує старе) | `None` (тому викладач сам повертає `True`) |
| `cache.get(k, default)` | читає; немає або прострочено → `default` | значення / `default` |
| `cache.add(k, v, t)` | записує **лише якщо ключа ще нема** | `True` — записав, `False` — ключ уже був |

Перевірка (у нас):

```
set_value('a', 1)      → True
get_value('a')         → 1
get_value('nope', 'def') → 'def'
add_value('a', 2)      → False   (ключ є — не перезаписав)
get_value('a')         → 1
add_value('b', 5)      → True
```

`@staticmethod` — метод без `self`: клас тут лише «папка» для функцій,
виклик `CacheService.get_value("key")` без створення об'єкта.

`cache.add` — основа «замка»: два процеси одночасно роблять
`add("lock:report", 1, 30)` — `True` отримає лише один, другий бачить
`False` і не запускає ту саму важку роботу двічі. У Redis це атомарно
(`SET key value NX EX 30`).

**Питання: що таке `CacheService` і навіщо він, якщо є `cache`?**

Це **наша обгортка** над `django.core.cache.cache` — клас-«пульт» з
трьома кнопками. Нічого нового він не вміє, лише перенаправляє виклики.
Навіщо:

- одне місце для роботи з кешем: захочемо додати префікс ключів, лог
  hit/miss чи `try/except` на випадок, що Redis впав, — правимо **тут**,
  а не в кожній в'юсі;
- в'юхи не знають, що «під капотом» (locmem чи Redis);
- у тестах легко підмінити один клас (`mock.patch`).

Як у 1С: загальний модуль `РаботаСКешем` з експортними функціями
`Записать(Ключ, Значение)`, `Получить(Ключ)` — замість того щоб у кожній
формі напряму лазити в регістр.

Пастка `get(key, default)`: якщо в кеш поклали `None`, `get` поверне
`default` — не відрізнити «немає» від «лежить None». Тому `None` у кеш
не кладуть.

### 1.10. `pip install redis django-redis`, файл `cache_experiments.py` (викладач, 20:46)

```powershell
pip install redis django-redis
```

| Пакет | Що це |
|---|---|
| `redis` | `redis-py` — Python-клієнт Redis. Потрібен і вбудованому `RedisCache` Django, і `django-redis` |
| `django-redis` | бекенд кешу `django_redis.cache.RedisCache` + `get_redis_connection()` (сирий клієнт) |

У нас уже стоять у загальному `.venv`: `redis` 8.1.0, `django-redis` 7.0.0.

Новий файл `catalog/cache_experiments.py` — поки заготовка:

```python
def run_cache_experiments():
    pass
```

`pass` — «нічого не робити»: тіло функції не може бути порожнім.
Сюди викладач складатиме досліди з кешем.

### 1.11. Redis у Docker

Пакети `redis`/`django-redis` — лише **клієнт**. Сам сервер Redis
потрібно запустити окремо — найпростіше в Docker (на Windows Redis
офіційно не ставиться):

```powershell
docker run -d --name redis29 -p 127.0.0.1:6379:6379 redis:7-alpine
docker ps                           # redis29  Up ...  127.0.0.1:6379->6379/tcp
docker exec redis29 redis-cli ping  # PONG
```

| Частина | Що означає |
|---|---|
| `-d` | у фоні, термінал вільний |
| `--name redis29` | ім'я контейнера — щоб потім `docker stop redis29` / `docker start redis29` |
| `-p 127.0.0.1:6379:6379` | порт комп'ютера → порт контейнера; `127.0.0.1` — лише локально |
| `redis:7-alpine` | образ Redis 7 на легкому Linux Alpine (~40 МБ) |
| `redis-cli ping` | консольний клієнт усередині контейнера; `PONG` — сервер живий |

Те саме через compose (`docker-compose.yml` поруч з `manage.py`):

```yaml
services:
  redis:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6379:6379"
```

`docker compose up -d` — запустити, `docker compose down` — зупинити.

Корисне в `redis-cli` (`docker exec -it redis29 redis-cli`):

```
KEYS *          усі ключі (лише для навчання — на проді повільно, там SCAN)
GET ключ        значення
TTL ключ        скільки секунд лишилось (-1 — вічно, -2 — немає)
FLUSHDB         очистити поточну базу
SELECT 1        перейти в базу №1 (їх 16: 0–15)
```

### 1.12. `CACHES` → Redis через `django-redis` (викладач, 20:49)

```python
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",   # "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "redis://127.0.0.1:6379/1",
        "TIMEOUT": 300,
        "OPTIONS": {
            #"MAX_ENTRIES": 1000,
            "CULL_FREQUENCY": 3,
        },
    }
}
```

Викладач закоментував `MAX_ENTRIES` (і, судячи з курсора, береться за
`CULL_FREQUENCY`) — як і казали в 1.8, Redis їх не використовує.
Старий бекенд лишив коментарем — щоб швидко повернутись на locmem.

`LOCATION` = `redis://` + хост + `:` + порт + `/` + **номер бази** (0–15).
`/1` — окрема база для кешу; базу 0 часто бере Celery.

Перевірка (у нас) — той самий `CacheService`, але дані вже в Redis:

```
CacheService.set_value('demo', 42, 60) → True
CacheService.get_value('demo')         → 42
CacheService.add_value('demo', 1)      → False
```

```powershell
docker exec redis29 redis-cli -n 1 KEYS '*'      # :1:demo
docker exec redis29 redis-cli -n 1 TTL ':1:demo'  # 60
```

Ключ у Redis — не `demo`, а **`:1:demo`**: Django додає
`KEY_PREFIX` (порожній) + `:` + **версію** (`VERSION`, за замовч. 1) + `:` + ключ.
Тому в `redis-cli` шукати треба з префіксом. `-n 1` — номер бази.

Код `CacheService` **не змінювали** — замінили лише `BACKEND`/`LOCATION`.
Ось навіщо обгортка і стандартний `cache` API.

(20:50) Остаточно:

```python
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",   # "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "redis://127.0.0.1:6379/1",
        "TIMEOUT": 300,
        "OPTIONS": {
            #"MAX_ENTRIES": 1000,
            #"CULL_FREQUENCY": 3,

            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        },
        "KEY_PREFIX": "django_redis_demo",
    }
}
```

| Параметр | Що означає |
|---|---|
| `CLIENT_CLASS` | який клієнт `django-redis` використовує. `DefaultClient` — звичайний, один сервер (він і так за замовч.). Є `ShardClient` (кілька серверів), `SentinelClient` (резервування) |
| `KEY_PREFIX` | приставка до **кожного** ключа — **не** в `OPTIONS`, а на рівні `"default"` |

Тепер у Redis ключ виглядає так:

```
django_redis_demo:1:demo
   KEY_PREFIX    :VERSION:ключ
```

Навіщо префікс: в одному Redis можуть жити кілька проєктів (або dev і
test) — без префікса їхні ключі `products_list` перетруть один одного.

### 1.13. Питання: які бувають види кешу

**А. Бекенди Django — ДЕ лежить кеш** (`CACHES["default"]["BACKEND"]`):

| Бекенд | Де | Спільний для процесів? | Коли |
|---|---|---|---|
| `locmem.LocMemCache` | пам'ять процесу | ні | розробка, тести; за замовч. |
| `redis.RedisCache` (вбудований) / `django_redis.cache.RedisCache` | сервер Redis | так | **продакшн** — найпопулярніше |
| `memcached.PyMemcacheCache` | сервер Memcached | так | лише ключ-значення, без типів даних і збереження на диск |
| `db.DatabaseCache` | таблиця в БД (`createcachetable`) | так | немає Redis, а кеш спільний потрібен |
| `filebased.FileBasedCache` | файли на диску | так (на одному сервері) | дешево, повільно |
| `dummy.DummyCache` | ніде | — | вимкнути кеш, не міняючи код |

**Б. Рівні в Django — ЩО кешуємо** (див. 0.4):

| Рівень | Як |
|---|---|
| весь сайт | `UpdateCacheMiddleware` + `FetchFromCacheMiddleware` |
| в'юха | `@cache_page(60 * 15)`; для CBV — `method_decorator(cache_page(...))` |
| фрагмент шаблону | `{% load cache %}{% cache 600 menu %}...{% endcache %}` |
| низький рівень | `cache.get / set / add / delete / get_or_set / incr` — наш `CacheService` |

**В. Де ще живе кеш по дорозі запиту:**

```
браузер ── CDN ── nginx ── Django (Redis) ── БД
 │          │       │          │              └ буфер сторінок PostgreSQL
 │          │       │          └ наш кеш
 │          │       └ proxy_cache
 │          └ статика й сторінки ближче до користувача (Cloudflare)
 └ Cache-Control, ETag — браузер навіть не робить запит
```

**Г. Стратегії — ЯК кеш узгоджується з БД:**

| Стратегія | Як | Плюс / мінус |
|---|---|---|
| **cache-aside** (lazy) | читаємо кеш → miss → БД → кладемо в кеш | найпоширеніша; перший запит повільний |
| **write-through** | при записі в БД одразу оновлюємо кеш | кеш завжди свіжий; запис повільніший |
| **write-behind** | пишемо в кеш, у БД — пізніше пачкою | дуже швидко; ризик втратити дані (урок 23: залишки в Redis → Celery) |
| **TTL** | запис сам зникає через N секунд | просто; дані можуть бути застарілі до N сек |
| **інвалідація** | при зміні — `cache.delete(key)` (сигнали `post_save`) | точно; треба знати всі ключі |

Як у 1С: модулі з повторним використанням — це «рівень низький, сховище
locmem, стратегія cache-aside + TTL платформи».

### 1.14. Низькорівневий кеш (low-level cache API)

«Низький рівень» — сам вирішуєш **що**, **під яким ключем** і **на скільки**
покласти. На відміну від `@cache_page` (кешує всю HTML-відповідь),
тут кешуємо будь-що: queryset → список, число, словник, результат
важкого розрахунку.

```python
from django.core.cache import cache   # кеш "default" з CACHES
```

Усі методи (перевірено на нашому Redis):

| Метод | Що робить | Результат у нас |
|---|---|---|
| `set(k, v, timeout)` | записати / перезаписати | — |
| `get(k, default=None)` | прочитати | значення або `default` |
| `add(k, v, timeout)` | записати, **лише якщо ключа нема** | `True` / `False` |
| `get_or_set(k, func, timeout)` | є → віддати; нема → викликати `func`, покласти, віддати | `computed`, повторно теж `computed` (функція вдруге **не** викликалась) |
| `set_many({...})` / `get_many([...])` | пачкою, один мережевий обмін | `{'a': 1, 'b': 2}` (відсутній `zzz` просто не потрапив у словник) |
| `delete(k)` / `delete_many([...])` | стерти | `True` |
| `has_key(k)` | чи є ключ | `True` / `False` |
| `incr(k, n=1)` / `decr(k)` | лічильник, атомарно в Redis | `1`, `11`, `10` |
| `touch(k, timeout)` | продовжити життя, не змінюючи значення | `True` |
| `clear()` | очистити **увесь** кеш (усю базу Redis №1!) | — |
| `ttl(k)` | скільки лишилось — **лише `django-redis`** | `5` |

`timeout`: число секунд; `None` — вічно; `0` — не зберігати; не вказано —
`TIMEOUT` з `settings` (у нас 300).

Пастки (перевірено):

- `incr` неіснуючого ключа → `ValueError: Key '...' not found` — спочатку
  `add(k, 0)`, потім `incr`;
- `version=2` — це **інший** ключ: `django_redis_demo:2:p` поруч з
  `django_redis_demo:1:p`. Підняти `VERSION` у `settings` = миттєво
  «забути» весь старий кеш;
- `clear()` при спільному Redis зітре й чужі ключі в цій базі.

**Типовий шаблон cache-aside** для каталогу:

```python
from django.core.cache import cache

from catalog.models import Product

PRODUCTS_KEY = "products:active"


def get_active_products():
    products = cache.get(PRODUCTS_KEY)
    if products is None:                      # miss
        products = list(
            Product.objects.filter(is_active=True)
            .select_related("category")
            .values("id", "name", "price", "category__name")
        )
        cache.set(PRODUCTS_KEY, products, 60 * 5)
    return products                           # hit або щойно пораховане


def invalidate_products():
    cache.delete(PRODUCTS_KEY)                # викликати після зміни товару
```

- `list(...)` — явно показує, що в кеш ідуть **готові дані** (див. 1.15:
  queryset теж можна, Django сам виконає запит при збереженні);
- `.values(...)` — словники замість об'єктів моделі: менше байтів у Redis,
  швидше серіалізація (pickle);
- те саме коротше: `cache.get_or_set(PRODUCTS_KEY, функція, 300)`;
- ключ — з усіх параметрів, що змінюють результат:
  `f"products:category:{slug}:page:{page}"`.

Як у 1С: `get_or_set` — це рівно виклик функції модуля з повторним
використанням: перший раз рахує, далі віддає збережене.

### 1.15. Питання: чи можна класти в кеш QuerySet

Можна. Кеш зберігає значення через `pickle`, а **pickle queryset-а
примусово виконує запит** і зберігає вже отримані рядки (документація
Django: «Pickling QuerySets»). Перевірено на нашому Redis:

```python
qs = Product.objects.filter(is_active=True).select_related("category")
cache.set("qs", qs, 60)        # 1 SQL-запит — саме тут queryset виконався
got = cache.get("qs")          # 0 запитів; тип — QuerySet, 9 товарів
[p.category.name for p in got] # 0 запитів — select_related теж збережено
got.filter(price__gt=10000)    # 1 запит! новий фільтр → знову в БД
```

| Що кладемо | Плюси | Мінуси |
|---|---|---|
| `qs` (queryset) | у шаблоні працює як звичайно: `p.category.name`, `p.get_absolute_url` | важкий pickle (об'єкти моделей); `.filter()` на ньому знову йде в БД |
| `list(qs)` | те саме, але явно «готовий список» | ті ж об'єкти моделей |
| `list(qs.values(...))` | легкий: прості `dict`, мало байтів | немає методів моделі, лише поля |

Пастки:

- **без `select_related`** у кеш потраплять товари без категорій →
  `p.category` після `get` зробить запит у БД **на кожен товар** (N+1 —
  урок 17), і кеш нічого не дасть;
- змінили модель (додали поле), а в Redis лежить старий pickle →
  помилки при розпакуванні. Лікується `cache.clear()` або підняттям
  `VERSION` у `CACHES`;
- кешувати треба **результат**, а не «рецепт»: кожен новий `.filter()`,
  `.order_by()`, `.count()` на кешованому queryset — це новий SQL.

### 1.16. Ключі кешу в одному місці — `catalog/services/cache_keys.py` (викладач, 21:02)

```python
class CacheKeys:
    PRODUCT_LIST = 'catalog:products:list'
    CATEGORY_LIST = 'catalog:categories:list'

    @staticmethod
    def product_detail(product_id):
        return f"catalog:products:detail:{product_id}"

    @staticmethod
    def category_detail(category_id):
        return f"catalog:categories:detail:{category_id}"

    @staticmethod
    def products_by_category(category_id):
        return f"catalog:products:category:{category_id}"
```

(21:04) Два види ключів:

| Вид | Приклад | Коли |
|---|---|---|
| **константа** | `CacheKeys.PRODUCT_LIST` | один на весь сайт: список усіх товарів |
| **метод-«фабрика»** | `CacheKeys.product_detail(5)` → `catalog:products:detail:5` | ключ залежить від параметра: на кожен товар — свій запис |

Ключ має містити **все, що змінює результат**: інакше картка товару 5
віддасться і для товару 7. Тому `product_id` — частина ключа.

Інвалідація стає простою: змінили товар 5 →
`cache.delete(CacheKeys.product_detail(5))` + `cache.delete(CacheKeys.PRODUCT_LIST)` +
`cache.delete(CacheKeys.products_by_category(product.category_id))`.

Навіщо окремий клас з константами:

- ключ пишеться **один раз** — в'юха кладе `CacheKeys.PRODUCT_LIST`,
  сигнал стирає `CacheKeys.PRODUCT_LIST`; одруківка в рядку
  (`'catalog:product:list'`) = кеш ніколи не скидається, і помилки ніхто
  не побачить. Одруківка в імені константи — одразу `AttributeError`;
- PyCharm підказує імена і показує, де ключ використовується.

Формат `додаток:сутність:що` через `:` — звичай Redis: у `redis-cli` і
GUI-клієнтах (RedisInsight) ключі групуються «папками» за двокрапкою.
У Redis повний ключ буде `django_redis_demo:1:catalog:products:list`.

Як у 1С: як `Перечисление` чи загальний модуль з константами-рядками
замість «магічних рядків» по всьому коду.

### 1.17. `ProductCacheService` — `catalog/services/product_cache_service.py` (викладач, 21:08)

```python
from django.core.cache import cache
from catalog.models import Product
from catalog.services.cache_keys import CacheKeys


class ProductCacheService:
    PRODUCT_LIST_TIMEOUT = 300
    PRODUCT_DETAIL_TIMEOUT = 600

    @staticmethod
    def get_product_list():
        key = CacheKeys.PRODUCT_LIST
        products = cache.get(key)
        if products:
            return products
        products = list(
            Product.objects.filter(is_active=True).select_related("category").values(
                "id",               # рядки 18–24 на скриншотах не видно —
                "name",             # поля відновлені за зразком get_product_detail
                "slug",
                "price",
                "stock",
                "category__name",
            )
        )
        cache.set(key, products, timeout=ProductCacheService.PRODUCT_LIST_TIMEOUT)
        return products

    @staticmethod
    def get_product_detail(product_id):
        key = CacheKeys.product_detail(product_id)
        product = cache.get(key)
        if product:
            return product
        product = (
            Product.objects.filter(id=product_id, is_active=True).values(
                "id",
                "name",
                "slug",
                "description",
                "price",
                "stock",
                "category_id",
                "category__name",
                "created_at",
                "updated_at",
            ).first()
        )
        if product:
            cache.set(
                key,
                product,
                timeout=ProductCacheService.PRODUCT_DETAIL_TIMEOUT
            )
        return product

    @staticmethod
    def invalidate_product_list():
        cache.delete(CacheKeys.PRODUCT_LIST)

    @staticmethod
    def invalidate_product_detail(product_id):   # (21:19) ім'я частково закрите підказкою PyCharm
        cache.delete(
            CacheKeys.product_detail(product_id)
        )
```

(21:13) `timeout=ProductCacheService.PRODUCT_LIST_TIMEOUT` — у
`@staticmethod` немає `self`/`cls`, тому до константи класу звертаються
через ім'я класу. Альтернатива — `@classmethod` і `cls.PRODUCT_LIST_TIMEOUT`.

`"category_id"` — сам стовпчик ForeignKey (число, без JOIN);
`"category__name"` — подвійне підкреслення = перехід по `ForeignKey`,
у словнику буде `'category__name': 'Laptops'` (JOIN робить сам `values`).

`get_product_detail` — той самий cache-aside, але ключ свій на кожен
товар (`catalog:products:detail:8`), TTL 10 хв. `.first()` — один
словник або `None`, якщо товару нема / неактивний. `if product:` перед
`cache.set` — **`None` у кеш не кладемо**.

`invalidate_product_list()` — «скинути» список: наступний
`get_product_list()` піде в БД і покладе свіжі дані.
`invalidate_product_detail(id)` — те саме для картки одного товару.

(21:22) Ще один метод — `get_products_by_category(category_id)`, ключ
`catalog:products:category:<id>`. У викладача рядки фільтра закрила
підказка PyCharm, а `values` не дописаний — у нас відновлено:

```python
    @staticmethod
    def get_products_by_category(category_id):
        key = CacheKeys.products_by_category(category_id)
        products = cache.get(key)
        if products:
            return products
        products = list(
            Product.objects.filter(
                category_id=category_id,
                is_active=True,
            ).values(
                "id",
                "name",
                "slug",
                "price",
                "stock",
            )
        )
        cache.set(key, products, timeout=ProductCacheService.PRODUCT_LIST_TIMEOUT)
        return products
```
Змінили товар → треба скинути **обидва**: і його картку, і список
(в ньому теж є ціна/назва цього товару).

Перевірка (у нас, лічильник SQL-запитів):

```
get_product_list()        1-й раз: 9 товарів, SQL 1   (miss)
                          2-й раз: 9 товарів, SQL 0   (hit)
get_product_detail(8)     1-й: SQL 1, 2-й: SQL 0      'Laptop Air 14', 'Laptops'
get_product_detail(99999) None, SQL 1 — і щоразу знову SQL 1
invalidate_product_list() → get_product_list(): SQL 1  (кеш скинуто)
```

Ключі в Redis: `django_redis_demo:1:catalog:products:list`,
`django_redis_demo:1:catalog:products:detail:8`.

Неіснуючий id щоразу йде в БД, бо `None` не кешуємо. Якщо хтось
перебирає id-шники (`/product/1`, `/product/2`...) — кожен запит б'є в
базу. Захист — «негативний кеш»: класти маркер `"__missing__"` на
коротко (30–60 с). Для навчального проєкту — не потрібно.

Це шаблон **cache-aside** з 1.14: читаємо кеш → є — віддаємо (hit) →
нема — БД → кладемо → віддаємо (miss).

| Що | Навіщо |
|---|---|
| `PRODUCT_LIST_TIMEOUT = 300`, `PRODUCT_DETAIL_TIMEOUT = 600` | TTL — константами класу: список 5 хв (міняється частіше), картка 10 хв |
| `list(...)` | у кеш — готові дані |
| `.values("id", ...)` | словники замість об'єктів — легше в Redis |

Зауваження до коду викладача:

- `if products:` — **порожній список `[]` теж «хибний»**. Якщо активних
  товарів 0, кеш щоразу вважатиметься порожнім і запит піде в БД
  (кеш не працює). Точніше: `if products is not None:`;
- `select_related("category")` разом з `.values(...)` нічого не дає:
  `values` сам робить JOIN, якщо попросити `"category__name"`. Без
  `category__...` у `values` — JOIN просто зайвий.

### 1.18. В'юхи: `catalog/views.py` (викладач, 21:27)

```python
from django.http import JsonResponse
from catalog.services.product_cache_service import ProductCacheService


def product_list(request):
    products = ProductCacheService.get_product_list()

    return JsonResponse({
        "count": len(products),
        "products": products
    })


def product_detail(request, product_id):
    product = ProductCacheService.get_product_detail(product_id)
    if not product:
        return JsonResponse({
            "error": "Product not found"
        },
            status=404)
    return JsonResponse(product
                        )   # (21:28) викладач дописує
```

`product_detail`: сервіс повернув `None` (товару нема або неактивний) →
`404` з JSON-помилкою; інакше — словник товару. `product_id` прийде з
адреси (`path("products/<int:product_id>/", ...)` — далі в `urls.py`).
Відступ `status=404)` у викладача «з'їхав» — працює, але читається
погано; за PEP 8: `return JsonResponse({"error": "..."}, status=404)`.

- в'юха **не знає про кеш** — просто просить у сервісу список. Уся
  логіка hit/miss — у `ProductCacheService` (тонкі в'юхи, товстий сервіс);
- `JsonResponse` — без DRF: словник → JSON, `Content-Type: application/json`;
- `price` — `Decimal`: звичайний `json.dumps` впаде (`TypeError`), але
  `JsonResponse` за замовчуванням використовує `DjangoJSONEncoder`, який
  перетворює `Decimal` на рядок `"45999.00"`, а дати — на ISO-рядок;
- `JsonResponse` приймає лише **словник**; список напряму — тільки з
  `safe=False`. Тому викладач обгорнув у `{"count", "products"}`.

### 1.19. `catalog/urls.py` (викладач, 21:31)

```python
from django.urls import path
from catalog import views

urlpatterns = [
    path('products/', views.product_list, name="product_list"),
    path('products/<int:product_id>', views.product_detail, name="product_detail"),
    path('products/', views.product_list, name="product_list"),   # копія — викладач переробляє (мабуть, під категорію)
]
```

- `<int:product_id>` — конвертер: бере з адреси число і передає у
  в'юху аргументом `product_id`; `/products/abc` → одразу 404;
- у викладача `'products/<int:product_id>'` **без `/` у кінці**, а список —
  з `/`. Працює, але непослідовно: `/products/5/` дасть 404. Django-звичай —
  слеш у кінці всюди (`APPEND_SLASH` сам доставить його до адреси без слеша,
  але не навпаки).

### 1.20. Головний `urls.py` — `include` (викладач, 21:32)

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include("catalog.urls")),   # викладач скопіював рядок admin/ і переробляє
]
```

`include` «приклеює» адреси застосунку до префікса: `api/` + `products/`
= `/api/products/`.

Перевірка (у нас, сервер 8029):

| Запит | Відповідь |
|---|---|
| `GET /api/products/` | `200` `{"count": 9, "products": [...]}` |
| `GET /api/products/8` | `200` `{"id": 8, "name": "Laptop Air 14", ..., "price": "38999.00", ...}` |
| `GET /api/products/8/` | `404` — слеша в маршруті нема (див. 1.19) |
| `GET /api/products/99999` | `404` `{"error": "Product not found"}` |

Після запитів у Redis: `...catalog:products:list` і `...catalog:products:detail:8`.

Пастка: `runserver` перезавантажується після зміни файла ~1–2 с — запит,
надісланий одразу після збереження, ще отримає старі маршрути (у нас
перші `curl` дали 404 саме через це).

У дереві проєкту викладача з'явився `requirements.txt` (вміст не видно;
зазвичай `pip freeze > requirements.txt`).

| Ключ | Що означає |
|---|---|
| `"default"` | псевдонім кешу; `from django.core.cache import cache` — це саме він. Можна мати кілька: `caches["sessions"]` |
| `BACKEND` | де зберігати: `locmem` (пам'ять процесу), `redis`, `db`, `filebased`, `dummy` (нічого не зберігає) |
| `LOCATION` | для `locmem` — просто **ім'я** сховища (розрізняє кілька locmem-кешів); для Redis — адреса `redis://...` |

`LocMemCache` — кеш **за замовчуванням**, навіть якщо `CACHES` не писати.
Плюси: нічого ставити не треба. Мінуси: живе в одному процесі
(gunicorn з 4 воркерами = 4 різні кеші), зникає при перезапуску сервера,
його не видно ззовні. Тому далі — заміна на Redis: міняємо лише
`BACKEND` і `LOCATION`, код в'юх не змінюється.

**Помилка викладача (20:19):** він скопіював рядок «Monitor UltraWide»,
щоб зробити з нього аксесуар, але виправив **не копію, а оригінал**:
тепер «Monitor UltraWide» лежить в `accessories` за 899 грн із залишком 50,
а справжнього монітора UltraWide (`monitors`, 18999, 5) у списку немає.
Мабуть, мала бути, напр., `("Wireless Mouse", "wireless-mouse",
'accessories', "899.00", 50)`. Переносимо як у нього.

Цикл: кортеж із 5 елементів розпаковується в `name, slug, category_slug,
price, stock`; `categories[category_slug]` — об'єкт категорії зі словника,
без запиту в БД.

(20:14) Ключ словника `categories` викладач змінив з `name` на `slug`:
у `products_data` третій елемент — саме slug категорії (`'laptops'`),
тож шукати будемо `categories['laptops']`. З `name` був би `KeyError`.

Ціна — рядком `"45999.00"`: далі, мабуть, `Decimal(price)` — саме для
цього імпорт `Decimal`. Лапки у викладача змішані (`"..."` і `'laptops'`) —
працює, але PEP 8 радить один стиль.

Рядки 1–8 на скриншоті сховані — імпорти відновлені за змістом.

| Що | Навіщо |
|---|---|
| список кортежів `(name, slug, description)` | дані окремо від логіки; цикл розпаковує кортеж у три змінні |
| `update_or_create(slug=..., defaults={...})` | шукає за `slug`; є — **оновлює** поля з `defaults`, немає — створює. Повертає `(об'єкт, created)` |
| `get_or_create` (для порівняння) | знайшов — **не чіпає**; змінив опис у коді → у базі лишиться старий |
| `category, _ = ...` | `_` — «мені це значення не потрібне» (тут прапорець `created`) |
| `categories[name] = category` | словник «назва → об'єкт», щоб товарам потім дати `categories["Laptops"]` без зайвих запитів |
| повторний запуск | дублів не буде — ключ пошуку `slug` унікальний |
| `Decimal` | для цін товарів: `Decimal("1199.99")` рядком, не з `float` |

Перевірка: після запуску в базі 5 категорій — Accessories, Components,
Laptops, Monitors, Smartphones (уже за алфавітом — `ordering = ['name']`).
