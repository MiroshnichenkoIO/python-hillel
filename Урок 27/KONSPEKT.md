# Урок 27 — DRF: пагінація, APIView та кастомні ендпоінти

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 26 — DRF: базовий CRUD з ViewSet та generics

### 0.1. Що було

```
REST                       — ресурс (адреса) + метод HTTP = дія; відповідь — JSON і код
DRF                        — rest_framework у INSTALLED_APPS, browsable API у браузері
ModelSerializer            — модель ⇄ JSON + перевірка вхідних даних (як ModelForm)
read_only_fields           — поля, які клієнт бачить, але не надсилає (id, created_at)
generics                   — окремий клас на дію: ListCreateAPIView, RetrieveUpdateDestroyAPIView
ModelViewSet               — один клас на весь CRUD: list, create, retrieve, update, destroy
router                     — DefaultRouter / SimpleRouter сам будує адреси для ViewSet
throttling                 — ліміт запитів: AnonRateThrottle, UserRateThrottle, throttle_classes
практика Product           — модель, серіалізатор, ViewSet, router, 12 тестів через APIClient
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| Серіалізатор | `serializer.is_valid()` перед `save()`; помилки → 400 з описом полів |
| generics | `queryset` + `serializer_class`, решту дає міксин |
| ViewSet | дії `list`/`retrieve`/…, а не методи `get`/`post` |
| router | лише для ViewSet; generics підключаються через `path()` |
| Імена адрес | router: `book-list`, `book-detail` (через дефіс) |
| `basename` | обов'язковий, якщо замість `queryset` — `get_queryset()` |
| Два `DefaultRouter` в одному корені | два `api-root` на одну адресу — працює перший |
| Тротлінг | перевищення ліміту → `429 Too Many Requests` |

### 0.3. Питання для самоперевірки

1. Чим `ListCreateAPIView` відрізняється від `ModelViewSet`? Скільки
   адрес треба для кожного?
2. Що повертає DRF, коли серіалізатор не пройшов перевірку? А коли
   об'єкта з таким `pk` немає?
3. Що додає `DefaultRouter` порівняно з `SimpleRouter`?
4. Як зробити `books/cheap/` у ViewSet (згадували `@action` у розд. 20.4)?
5. Який код відповіді при перевищенні тротлінгу?

### 0.4. Місток до уроку 27 — від «готового CRUD» до своїх ендпоінтів

На уроці 26 майже все робили **готові класи**: `ModelViewSet` дав п'ять
дій, router — адреси. Але реальний API рідко обмежується CRUD:

| Проблема | Що сьогодні |
|---|---|
| `GET /api/books/` віддає **всі** 100 000 книжок одним JSON | **пагінація**: `PageNumberPagination`, `LimitOffsetPagination`, `CursorPagination` |
| потрібна дія, яка не «створити/прочитати/змінити/видалити» (статистика, «купити», «опублікувати») | **кастомні ендпоінти**: `@action(detail=True/False)` у ViewSet |
| логіка не прив'язана до моделі чи потрібен повний контроль | **`APIView`**: свої методи `get`, `post`… як у звичайному CBV |

| Що вже знаємо | Де знадобиться сьогодні |
|---|---|
| пагінація `Paginator`, `paginate_by` (урок 13) | `PageNumberPagination`, `page_size`, `?page=2` |
| CBV `View` з методами `get`/`post` (урок 13) | `APIView` — той самий принцип, але `Request`/`Response` DRF |
| `generics` побудовані з міксинів (урок 26) | `GenericAPIView` = `APIView` + `queryset`, серіалізатор, пагінація |
| `@action` (урок 26, розд. 20.4) | `detail=True/False`, `methods=["post"]`, `url_path` |
| `REST_FRAMEWORK` у `settings.py` (тротлінг) | туди ж `DEFAULT_PAGINATION_CLASS`, `PAGE_SIZE` |

Ієрархія, яку сьогодні побачимо зверху донизу:

```
View (Django)
 └─ APIView                  — Request/Response, права, тротлінг, автентифікація
     └─ GenericAPIView       — + queryset, serializer_class, pagination_class
         ├─ generics.*       — + міксини (ListModelMixin, CreateModelMixin…)
         └─ GenericViewSet   — + дії замість методів, router
             └─ ModelViewSet — + всі п'ять міксинів
```

### 0.5. Як у 1С

| Python / DRF | 1С |
|---|---|
| пагінація | вибірка порціями: `ВЫБРАТЬ ПЕРВЫЕ N` + «наступна сторінка» в динамічному списку |
| `APIView` | HTTP-сервіс, де обробник шаблону написаний вручну |
| `@action` | додатковий шаблон URL у тому ж HTTP-сервісі (`/books/{id}/publish`) |
| `Response(data, status=...)` | `Новый HTTPСервисОтвет(КодСостояния)` + `УстановитьТелоИзСтроки` |

---

## 1. Практика: продовжуємо core1 — `LibraryStatsAPIView` (APIView)

Проєкт `core1` з уроку 26 скопійовано в `Урок 27\практика\core1`
(урок 26 лишився як був). Середовище — те саме:
`Урок 26\практика\.venv` (Django 5.2 + DRF 3.18).

Викладач дописує в `books/views.py` в'юху статистики бібліотеки —
перший `APIView` курсу.

```python
from rest_framework import generics, viewsets
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Avg, Count
from .models import Book
from .serializers import BookSerializer

# ... BookListView, BookCreateView, BookDetailView, BookViewSet — як на уроці 26


class LibraryStatsAPIView(APIView):
    def get(self, request):
        stats = Book.objects.aggregate(
            total_books=Count("id"),
            average_price=Avg("price"),
        )
        return Response({
            "status": "success",
            "data": stats
        })
```

Рядки 1–4 імпортів на екрані сховані (видно з 5-го: `Avg, Count`);
`APIView` і `Response` — наше відновлення за кодом класу.

### 1.1. Що тут

| Рядок | Що робить |
|---|---|
| `class ...(APIView)` | «голий» API-клас: немає `queryset`, `serializer_class`, пагінації — усе вручну |
| `def get(self, request)` | метод HTTP, як у звичайному CBV `View` (урок 13), а не дія `list` як у ViewSet |
| `aggregate(...)` | один SQL-запит, повертає **словник**: `{"total_books": 5, "average_price": Decimal("312.40")}` |
| `Count("id")` | `COUNT(id)` — скільки книг |
| `Avg("price")` | `AVG(price)` — середня ціна |
| `Response({...})` | DRF сам перетворить словник у JSON (або browsable API у браузері) |

Відповідь виглядатиме так:

```json
{
    "status": "success",
    "data": {
        "total_books": 5,
        "average_price": 312.4
    }
}
```

### 1.2. Нюанси

- **Серіалізатор не потрібен**: віддаємо не модель, а готовий словник з
  числами. `Response` приймає будь-які dict/list/str/числа.
- `price` — `DecimalField`, тому `Avg` дає `Decimal`; JSON-енкодер DRF
  перетворює його на число (`312.4`). Довгий хвіст типу `312.4000000`
  можна прибрати `round(...)` або `output_field`.
- **Порожня таблиця**: `Count` → `0`, а `Avg` → `None` (у JSON — `null`).
  Клієнт має бути до цього готовий.
- `aggregate` vs `annotate` (урок 11): `aggregate` — один підсумок на
  всю вибірку (словник), `annotate` — значення **для кожного** рядка
  (queryset).
- Router `APIView` не підключає — тільки `path(..., LibraryStatsAPIView.as_view())`
  (розд. 2).

### 1.3. Як у 1С

`aggregate` — запит `ВЫБРАТЬ КОЛИЧЕСТВО(Ссылка), СРЕДНЕЕ(Цена) ИЗ Справочник.Книги`
без `СГРУППИРОВАТЬ`: один рядок з підсумками. `APIView.get` — обробник
методу GET шаблону HTTP-сервісу, який вручну збирає відповідь.

## 2. Адреса для статистики: `books/urls.py` (20:22)

```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BookListView, BookCreateView, BookDetailView, BookViewSet, LibraryStatsAPIView

router = DefaultRouter()
router.register(r'books', BookViewSet, basename='book')

urlpatterns = [
    path('', include(router.urls)),
    path('stats/', LibraryStatsAPIView.as_view(), name='library-stats'),
    # path('books/', BookListView.as_view(), name='book_list'),
    # path('books/create/', BookCreateView.as_view(), name='book_create'),
    # path('books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
```

На скриншоті викладач ще набирав: імпорт обірвано на `BookViewSet, `, а в
рядку `path('stats/', admin.site.urls)` стояв скопійований з
`core1/urls.py` `admin.site.urls` (PyCharm підсвітив 2 помилки — `admin`
не імпортовано). Дописано очевидне: `LibraryStatsAPIView` в імпорт і
`.as_view()` — **наше припущення**.

Generics-адреси викладач **закоментував** — тепер `/api/books/` обслуговує
лише `BookViewSet` через router (конфлікт з уроку 26, розд. 14.2, зник).

### 2.1. Перевірка

```
GET /api/stats/   (Accept: application/json)
{"status":"success","data":{"total_books":2,"average_price":100000.0}}
```

У нашій базі дві книги; `Decimal` з `Avg` прийшов числом `100000.0`.

### 2.2. Нюанси

- `APIView` → завжди `.as_view()` у `path`, як будь-який CBV.
- Спочатку `name` не було; за хвилину (20:25) викладач дописав
  `name='library-stats'` — тепер працює `reverse("library-stats")`.
  Через **дефіс**, як імена router (`book-list`), а не як наші generics
  (`book_list`).
- `'stats/'` стоїть **після** `include(router.urls)` — не страшно, router
  не має адреси `stats/`, конфлікту немає. Але якби зареєстрували
  ViewSet з префіксом `stats`, перемагав би той, хто вище.
- Сторінка `api-root` (`/api/`) про `stats/` **не знає** — у ній лише
  те, що зареєстровано в router.

### 2.3. Демонстрація у браузері (20:25)

Викладач додав книгу через адмінку (`POST /admin/books/book/add/ 302`) і
відкрив `http://127.0.0.1:8000/api/stats/`:

```
Library Stats Api                       [OPTIONS] [GET ▾]
GET /api/stats/

HTTP 200 OK
Allow: GET, HEAD, OPTIONS
Content-Type: application/json
Vary: Accept

{
    "status": "success",
    "data": {
        "total_books": 2,
        "average_price": 1250.0
    }
}
```

Що видно:

- **Заголовок `Library Stats Api`** DRF зробив з імені класу:
  `LibraryStatsAPIView` → прибрав `View`, розбив за великими літерами.
- **Хлібні крихти `Api Root / Library Stats Api`** — бо адреса лежить
  під `/api/`, а там `api-root` від `DefaultRouter`.
- **`Allow: GET, HEAD, OPTIONS`** — дозволено лише те, для чого є метод
  у класі (`get`); `HEAD` DRF дає разом з `get`, `OPTIONS` — завжди.
  `POST` на цю адресу → `405 Method Not Allowed`.
- **Форми внизу немає** — немає `post` і серіалізатора, тож
  browsable API нічого не пропонує створити (на відміну від `/api/books/`).
- Журнал сервера: `"GET /api/stats/ HTTP/1.1" 200 5465` — 5465 байт,
  бо браузер отримав HTML-сторінку browsable API, а не голий JSON
  (у нас через `Accept: application/json` — кілька десятків байт).

## 3. Нова модель `Review` — відгуки до книги (`books/models.py`, 20:52)

```python
class Book(models.Model):
    # ... поля як на уроці 26

    def __str__(self):
        return f"{self.title} - {self.author}"


class Review(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, verbose_name='reviews')
    author_name = models.CharField(max_length=100, verbose_name="review author")
    text = models.TextField(blank=True, verbose_name="review text")
    rating = models.PositiveIntegerField(verbose_name="Rating (1-5)")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.author_name} for {self.book.title}"
```

Перший варіант (20:52) мав `rating = PositiveIntegerField(default=0,
verbose_name="review rating")` і не мав `created_at` та `__str__`;
викладач одразу доробив до коду вище. На екрані курсор стояв між `by` і
`{` (`"Review by{self...`), потім рядок став остаточним:
`"Review by {self.author_name} for {self.book.title}"`.

Міграцію викладач ще не показав. У нашій копії першу `0002_review.py`
відкотили (`migrate books 0001`), видалили й створили наново під
остаточну модель — інакше `makemigrations` запитав би default для
`created_at` (`auto_now_add` на вже наявній таблиці).

### 3.1. Що нового

| Що | Навіщо |
|---|---|
| `Book.__str__` | у нашій копії його не було — тепер в адмінці й у `<select>` книга видна як «Назва - Автор», а не `Book object (1)` |
| `ForeignKey(Book, on_delete=CASCADE)` | один до багатьох: у книги багато відгуків; книгу видалили → її відгуки теж |
| `PositiveIntegerField` | ціле ≥ 0 (на рівні БД — `CHECK`); від'ємну оцінку база не прийме |
| `rating` без `default` | оцінка обов'язкова; підпис «Rating (1-5)», але межу 1–5 ніщо не перевіряє: 0 чи 100 база прийме — потрібні `MinValueValidator(1)`, `MaxValueValidator(5)` або перевірка в серіалізаторі |
| `created_at`, `auto_now_add=True` | дата ставиться сама при створенні; у формах/серіалізаторі поле лише для читання |
| `Review.__str__` | `Review by Іван for Кобзар` — береться лише назва книги (`self.book.title`), а не весь `Book.__str__` («Кобзар - Шевченко»). Кожен виклик лізе в БД за книгою; у списках — `select_related("book")` |

### 3.2. Увага: `verbose_name='reviews'` у `ForeignKey`

Найімовірніше, малося на увазі **`related_name='reviews'`** — ім'я
зворотного зв'язку, щоб писати `book.reviews.all()`. З `verbose_name`
це лише підпис поля в адмінці («reviews» над вибором книги), а зворотний
зв'язок лишається стандартним:

```python
book.review_set.all()   # працює зараз
book.reviews.all()      # AttributeError, поки немає related_name
```

Перенесено **як у викладача**; якщо далі він напише `book.reviews` (а для
вкладеного серіалізатора чи `@action` відгуків це дуже ймовірно) —
доведеться змінити на `related_name='reviews'` + нова міграція.

Ще дрібниця: підписи `Review` англійською («review author»), а в `Book`
— українською.

### 3.3. Як у 1С

`Review` з `ForeignKey(Book)` — як підлеглий довідник «Відгуки» з
власником «Книги»: власника видалено — підлеглі теж. `related_name` —
як ім'я, під яким до підлеглих звертаються від власника.

## 4. Вкладений серіалізатор: `ReviewSerializer` і `BookDetailSerializer` (`books/serializers.py`)

```python
from rest_framework import serializers
from .models import Book, Review


class BookSerializer(serializers.ModelSerializer):
    ...  # як на уроці 26


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "author_name", "text", "rating", "created_at"]


class BookDetailSerializer(serializers.ModelSerializer):
    reviews = ReviewSerializer(many=True, read_only=True)

    class Meta:
        model = Book
        fields = ["id", "title", "author", "description", "price", "published_date", "reviews"]
```

Рядки 1–11 на екрані сховані; за нумерацією (`ReviewSerializer` з 12-го)
перед ним лише наш `BookSerializer`, а в імпорт додано `Review` —
**наше відновлення**.

### 4.1. Що тут

| Що | Навіщо |
|---|---|
| `ReviewSerializer` | відгук у JSON; поля `book` немає — книга й так зрозуміла з того, всередині чого відгук |
| `reviews = ReviewSerializer(many=True, ...)` | **вкладений серіалізатор**: у книзі — список відгуків `[{...}, {...}]` |
| `many=True` | відгуків багато → список, а не один об'єкт |
| `read_only=True` | відгуки лише показуються; створювати їх через книгу не можна (для запису вкладених DRF вимагає свій `create()`) |
| `BookDetailSerializer` | окремий серіалізатор для **однієї** книги (детально, з відгуками); для списку лишається легкий `BookSerializer` |

Очікувана відповідь `GET /api/books/1/`:

```json
{
    "id": 1,
    "title": "Кобзар",
    "author": "Шевченко",
    "description": "",
    "price": "250.00",
    "published_date": "2026-11-09T20:43:00Z",
    "reviews": [
        {"id": 1, "author_name": "Іван", "text": "Супер", "rating": 5, "created_at": "..."}
    ]
}
```

### 4.2. Перевірка: поле `reviews` мовчки зникає

Ім'я поля `reviews` → DRF шукає `book.reviews`. А в моделі (розд. 3.2)
`ForeignKey(..., verbose_name='reviews')`, не `related_name`, тому
атрибута `book.reviews` немає — є лише `book.review_set`.

Перевірка в нашій копії (`BookDetailSerializer(Book.objects.first()).data`):

```
{'id': 4, 'title': ..., 'price': '100000.00', 'published_date': '...'}
```

**Ні помилки, ні `reviews`.** Причина: для поля з `read_only=True`
(тобто `required=False`) DRF при `AttributeError` кидає `SkipField` і
просто пропускає поле. Без `read_only` була б помилка
`Got AttributeError when attempting to get a value for field 'reviews'`.

Тиха пастка: API «працює», але відгуків ніколи не видно.

Виправлення (будь-яке одне):

```python
# 1) у моделі — правильний зворотний зв'язок (+ нова міграція)
book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews')

# 2) або в серіалізаторі — вказати справжнє ім'я
reviews = ReviewSerializer(many=True, read_only=True, source="review_set")
```

У нашій копії поки **як у викладача**; виправляємо, коли скаже.

### 4.3. Як у 1С

Вкладений серіалізатор — як таблична частина у відповіді HTTP-сервісу:
шапка документа (книга) + масив рядків (відгуки) в одному JSON.

## 5. Фільтрація: `django_filters` в `INSTALLED_APPS` (`core1/settings.py`, 20:34)

```python
INSTALLED_APPS = [
    ...
    'books',
    'rest_framework',
    'django_filters',
]
```

(У нашій копії ще `"products"` з уроку 26 і подвійні лапки — так
згенерував Django; на роботу не впливає.)

Пакет ставиться окремо:

```
pip install django-filter        # у нас — django-filter 26.2
```

### 5.1. Пастка з іменами

| Де | Як пишеться |
|---|---|
| `pip install` | `django-filter` (дефіс, **однина**) |
| `INSTALLED_APPS`, `import` | `django_filters` (підкреслення, **множина**) |

`pip install django-filters` (з `s`) ставить **інший**, сторонній пакет.
Перевірка: `pip show django-filter`.

### 5.2. Навіщо

`django-filter` дає фільтри через параметри адреси без ручного коду:
`/api/books/?author=Шевченко&price__lt=300`. У DRF підключається через
`DjangoFilterBackend` (у `REST_FRAMEWORK` або `filter_backends` в'юхи) і
`filterset_fields` — продовження очікуємо далі.

### 5.3. Як у 1С

Як відбір динамічного списку: `Отбор.Автор = "Шевченко"`, тільки умови
приходять у рядку запиту URL.

## 6. Пагінація і фільтр-бекенд для всього API: `REST_FRAMEWORK` (20:35)

```python
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '5/minute',
        'user': '10/minute',
    },
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 5,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
    ]
}
```

Ліміти тротлінгу у викладача `5/minute` і `10/minute` (у нашій копії
уроку 26 було `100/day` / `1000/day`) — поставлено як у нього. Для
анонімного клієнта це лише 5 запитів на хвилину: при активному тестуванні
в браузері швидко прилетить `429`.

### 6.1. Що додалося

| Ключ | Що робить |
|---|---|
| `DEFAULT_PAGINATION_CLASS` | пагінація для **всіх** списків (`list` у ViewSet, `ListAPIView`) |
| `PAGE_SIZE: 5` | 5 записів на сторінку; без нього пагінація не вмикається |
| `DEFAULT_FILTER_BACKENDS` | `DjangoFilterBackend` для всіх в'юх; але фільтрує лише там, де вказано `filterset_fields` / `filterset_class` |

### 6.2. Перевірка: список став «конвертом»

```
GET /api/books/
{"count": 2, "next": null, "previous": null, "results": [{...}, {...}]}
```

Раніше (урок 26) був голий список `[{...}, {...}]`. Тепер:

| Поле | Що |
|---|---|
| `count` | скільки всього записів (окремий `SELECT COUNT(*)`) |
| `next` / `previous` | повні адреси сусідніх сторінок: `.../api/books/?page=2` або `null` |
| `results` | записи поточної сторінки |

Сторінку обирають параметром `?page=2`; неіснуюча сторінка → `404
{"detail": "Invalid page."}`.

`/api/stats/` не змінився: `APIView` пагінацію сам не застосовує — вона
працює лише в `GenericAPIView` і нащадках (`generics`, ViewSet).

### 6.3. Пастки

- **Клієнти ламаються**: хто чекав список, тепер отримує словник — дані
  в `results`. Тести уроку 26 на `len(response.data)` треба міняти на
  `response.data["results"]` / `["count"]`.
- **Порядок**: `Book.objects.all()` без `order_by` → Django попереджає
  `UnorderedObjectListWarning`, а записи можуть «перескакувати» між
  сторінками. Лікується `queryset = Book.objects.order_by("id")` або
  `class Meta: ordering = [...]`.
- `PageNumberPagination` за замовчуванням **не** дає клієнту змінювати
  розмір сторінки (`?page_size=` ігнорується) — для цього потрібен свій
  клас з `page_size_query_param`.

### 6.4. Як у 1С

Як динамічний список, що підвантажує записи порціями: `count` — «Всього
записів», `next` — кнопка «наступна порція». Запит —
`ВЫБРАТЬ ПЕРВЫЕ 5 ... УПОРЯДОЧИТЬ ПО`, і без `УПОРЯДОЧИТЬ` порядок теж не
гарантований.

### 6.5. Імпорти `books/views.py` повністю (20:36)

```python
from rest_framework import generics, viewsets
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Avg, Count
from django_filters.rest_framework import DjangoFilterBackend
from .models import Book
from .serializers import BookSerializer
```

Тепер видно й рядки, сховані в розд. 1: `Response` іде перед `APIView`,
додано `UserRateThrottle` і `DjangoFilterBackend`. PyCharm показує
`DjangoFilterBackend` сірим — **поки не використаний** (бекенд уже
глобально в `REST_FRAMEWORK`). Імпорт знадобиться, якщо вказати бекенд
для окремої в'юхи: `filter_backends = [DjangoFilterBackend]`.

## 7. Фільтри у `BookViewSet` (20:37)

```python
class BookViewSet(viewsets.ModelViewSet):
    """ViewSet, який автоматично надає операції: list, create, retrieve, update, partial_update, destroy"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = ('title', 'author')
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
```

### 7.1. Що тут

| Атрибут | Що робить |
|---|---|
| `filter_backends = (DjangoFilterBackend,)` | бекенд для цієї в'юхи; **замінює** (а не доповнює) `DEFAULT_FILTER_BACKENDS` — тут те саме, тож дублювання |
| `filterset_fields = ('title', 'author')` | за якими полями можна фільтрувати: `?title=...&author=...` — **точний збіг** (`=`) |
| `throttle_classes = [...]` | тротлінг саме для цієї в'юхи; теж дублює глобальний (розд. 6) |

`(DjangoFilterBackend,)` — **кортеж з одного елемента**, кома обов'язкова:
`(DjangoFilterBackend)` — це просто клас у дужках, і DRF впаде, бо
спробує його перебрати. У `throttle_classes` — список; обидва варіанти
працюють.

Червона позначка PyCharm біля `filterset_fields` — підказка IDE (атрибута
немає у батьківському класі `ModelViewSet`, його читає
`DjangoFilterBackend`); на роботу не впливає.

### 7.2. Перевірка (наша база: 2 книги «Хз» / «Я»)

```
/api/books/?author=Я               → count 2
/api/books/?author=xxx             → count 0, results []
/api/books/?title=Хз&author=Я      → count 2   (умови через AND)
/api/books/?price=1                → count 2   (поля немає в filterset_fields — параметр ігнорується)
```

Фільтр і пагінація працюють разом: спочатку фільтр, потім `count` і
сторінки рахуються вже по відфільтрованому.

### 7.3. Пастки

- Збіг **точний і чутливий до регістру**: `?author=я` не знайде «Я».
  Для «містить» — `filterset_fields = {"title": ["icontains"], "price": ["lt", "gt"]}`
  → `?title__icontains=хз&price__lt=300`.
- Невідомий параметр (`?price=1`) мовчки ігнорується — клієнт не
  дізнається, що фільтр не спрацював.
- Фільтр діє лише на `list`; на `/api/books/4/?author=xxx` він теж
  накладається на `queryset` → **404**, якщо книга не підходить.
- У browsable API з'являється кнопка **Filters** з формою по цих полях.

### 7.4. Як у 1С

`filterset_fields` — перелік полів, за якими в динамічному списку
дозволено «Встановити відбір»; `?author=Я` — `Отбор.Автор = "Я"`
(вид порівняння «Рівно»).

## 8. `filter_fields` замість `filterset_fields` (20:38)

Викладач змінив рядок:

```python
    filter_fields = ('author', 'price')
```

а в терміналі зробив `python manage.py makemigrations` → `0002_review.py`,
`+ Create model Review` (те саме, що в нас, розд. 3).

### 8.1. Перевірка: фільтр мовчки вимкнувся

```
/api/books/?author=xxx   → count 2   (з filterset_fields було 0)
/api/books/?price=1      → count 2
```

`filter_fields` — **стара назва** з django-filter 1.x. З версії 2.0
вона перейменована на `filterset_fields`; у нашій 26.2 старе ім'я
`DjangoFilterBackend` не читає. Помилки немає — це просто «зайвий»
атрибут класу, тому всі параметри ігноруються і повертається весь
список. Кнопки Filters у browsable API теж не буде.

Перенесено **як у викладача**. Виправлення — повернути нову назву:

```python
    filterset_fields = ('author', 'price')
```

Тоді `?price=100000` — точна ціна; для діапазону —
`filterset_fields = {"price": ["lt", "gt"]}` → `?price__lt=300`.

### 8.2. Виправлено в нашій копії

```python
    filterset_fields = ('author', 'price')
```

```
/api/books/?author=xxx     → count 0
/api/books/?price=100000   → count 2   (точний збіг DecimalField)
/api/books/?price=1        → count 0
```

У викладача лишилось `filter_fields` — у нього фільтр не працює.

### 8.3. Як помітити такі речі

- Перевіряти фільтр **запитом, який має повернути порожньо**
  (`?author=xxx`). Якщо приходить усе — фільтр не працює.
- У тесті: `assert response.data["count"] == 0`.

### 8.4. «Фільтр не працює» у браузері — а це був інший сервер

У браузері на `127.0.0.1:8000/api/books/?author=Я&id="4"` прийшов
**голий список** `[...]` без `count`/`results` — тобто без пагінації,
якої в уроці 27 не може не бути. Виявилось: на порту 8000 ще з 10.11
працював сервер **уроку 26**, а новий сервер уроку 27 «теж» зайняв 8000.

Чому так: `runserver` на Windows ставить `SO_REUSEADDR`, і другий процес
відкриває той самий порт **без помилки** `Address already in use`, але
запити далі отримує перший. Рішення — інший порт
(`runserver 8027`) або зупинити старий сервер.

Ознаки «не той сервер»: формат відповіді не відповідає налаштуванням
(немає пагінації), немає кнопки **Filters**, у терміналі нового сервера
не з'являються рядки запитів.

Ще з того URL: `id="4"` не фільтрує — `id` немає в `filterset_fields`,
параметр ігнорується; та й лапки потрапили б у значення (`%224%22`).
Одна книга — це адреса `/api/books/4/`.

## 9. Демонстрація: фільтр за двома полями (наша копія)

Додано 7 книг (скриптом через ORM, `get_or_create` — повторний запуск
не дублює; через API не можна: анонімний ліміт 5/хв):

| id | Назва | Автор | Ціна |
|---|---|---|---|
| 6 | Кобзар | Тарас Шевченко | 250 |
| 7 | Гайдамаки | Тарас Шевченко | 180 |
| 8 | Катерина | Тарас Шевченко | 250 |
| 9 | Захар Беркут | Іван Франко | 300 |
| 10 | Борислав сміється | Іван Франко | 250 |
| 11 | Лісова пісня | Леся Українка | 200 |
| 12 | Тіні забутих предків | Михайло Коцюбинський | 220 |

```
/api/books/?author=Тарас Шевченко&price=250  → count 2: Кобзар, Катерина
/api/books/?author=Іван Франко&price=250     → count 1: Борислав сміється
/api/books/?author=Тарас Шевченко&price=300  → 429 Too Many Requests
```

- Два параметри = **AND**: Шевченко і 250 — це 2 з 3 його книг
  (Гайдамаки 180 відсіяно); 250 без автора дало б 3 книги.
- `price=250` збігається з `250.00` — `DecimalField` порівнює числа, не
  рядки.
- Пробіл в автора в адресі кодується (`%20`) — браузер і `requests`
  роблять це самі.
- Третій запит упав на **тротлінгу** `anon: 5/minute` (розд. 6): за
  хвилину вже було 5 запитів. Через хвилину проходить — і дає `count 0`.
  У браузері так само: кілька оновлень — і 429 з
  `"Request was throttled. Expected available in N seconds."`

## 10. Як зробити фільтр діапазону (питання на занятті)

`filterset_fields = ('author', 'price')` дає лише **точний збіг**
(`price=250`). Для «від — до» є три способи.

### 10.1. Словник у `filterset_fields` — найкоротше

```python
class BookViewSet(viewsets.ModelViewSet):
    ...
    filterset_fields = {
        "price": ["gte", "lte"],
        "author": ["exact", "icontains"],
    }
```

DRF/django-filter створить параметри `ім'я__lookup`:

```
price__gte, price__lte, author, author__icontains
```

```
/api/books/?price__gte=200&price__lte=250
→ Лісова пісня 200, Тіні забутих предків 220, Кобзар 250, Катерина 250, Борислав сміється 250
```

`"exact"` треба вписати явно, інакше `?author=...` зникне. Інші
lookup: `gt`, `lt`, `in`, `range`, `contains`, `startswith`,
`year`…

### 10.2. Свій `FilterSet` — красиві імена і `RangeFilter`

```python
# books/filters.py
import django_filters
from .models import Book


class BookFilter(django_filters.FilterSet):
    price = django_filters.RangeFilter()
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    published = django_filters.DateFromToRangeFilter(field_name="published_date")

    class Meta:
        model = Book
        fields = ["author"]
```

```python
# books/views.py
from .filters import BookFilter


class BookViewSet(viewsets.ModelViewSet):
    ...
    filterset_class = BookFilter      # замість filterset_fields
```

| Фільтр | Параметри в адресі |
|---|---|
| `RangeFilter()` на `price` | `?price_min=200&price_max=250` (суфікси `_min` / `_max`) |
| `NumberFilter(lookup_expr="gte")` | `?min_price=250` — свої імена |
| `DateFromToRangeFilter` | `?published_after=1880-01-01&published_before=1912-12-31` |
| `Meta.fields = ["author"]` | `?author=...` точний збіг |

Перевірено скриптом на нашій базі:

```
price_min=200 & price_max=250                → ті самі 5 книг, що в 10.1
min_price=250                                → 250, 250, 250, 300, 100000, 100000
published_after=1880-01-01 & ..._before=1912-12-31
                                             → Лісова пісня, Тіні…, Борислав…, Захар Беркут
price_min=abc                                → помилка "Enter a number." (в API — 400)
```

Межі **включні** (`gte`/`lte`); можна задати лише одну межу.

### 10.3. Що обрати

| Потреба | Спосіб |
|---|---|
| швидко, імена `price__gte` влаштовують | словник у `filterset_fields` |
| гарні імена, дати, кілька фільтрів на поле, власна логіка (`method=`) | `FilterSet` + `filterset_class` |
| пошук по тексту в кількох полях | `SearchFilter` (`?search=...`) — окремий бекенд DRF |

### 10.4. Пастка: `icontains` і кирилиця в SQLite

```
author__icontains=шевч    → []            (!)
author__icontains=Шевч    → Гайдамаки 180
author__icontains=франко  → []
```

SQLite `LIKE` без урахування регістру працює **лише для латиниці**;
для кирилиці «ш» ≠ «Ш». На PostgreSQL (`UPPER(...) LIKE UPPER(...)`)
такої проблеми немає. На SQLite — шукати з правильним регістром або
зберігати окреме поле в нижньому регістрі.

### 10.5. Як у 1С

`price__gte` / `price__lte` — відбір з видом порівняння «Більше або
дорівнює» / «Менше або дорівнює»; `RangeFilter` — вид «Інтервал включно»
(`ВидСравненияКомпоновкиДанных.ИнтервалВключаяГраницы`).

## 11. Свій `BookFilter` у `books/filters.py` (викладач, 20:56)

```python
import django_filters
from .models import Book


class BookFilter(django_filters.FilterSet):
    title = django_filters.CharFilter(field_name='title', lookup_expr='icontains')
    author = django_filters.CharFilter(field_name='author', lookup_expr='icontains')
    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
```

Підключення у `BookViewSet` на екрані не показано; з журналу видно, що
`?min_price=750&max_price=1400` працює, тож у в'юсі — `filterset_class`.
**Наше відновлення:**

```python
from .filters import BookFilter


class BookViewSet(viewsets.ModelViewSet):
    ...
    filter_backends = (DjangoFilterBackend,)
    filterset_class = BookFilter
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
```

`filterset_fields` прибрано: якщо є `filterset_class`, він має
перевагу, а `filterset_fields` ігнорується.

### 11.1. Що тут

| Фільтр | Параметр | SQL |
|---|---|---|
| `CharFilter(..., 'icontains')` на `title` | `?title=кобз` | `title LIKE '%кобз%'` |
| те саме на `author` | `?author=Shevch` | частина імені, без регістру |
| `NumberFilter(..., 'gte')` | `?min_price=750` | `price >= 750` |
| `NumberFilter(..., 'lte')` | `?max_price=1400` | `price <= 1400` |

Спершу `from .models import Book` був сірим — у класі не було `Meta`.
За хвилину викладач дописав `Meta` (розд. 11.4).

### 11.2. Журнал сервера викладача

```
GET /api/books/?author=Shevchenko&price=1000.00     200
GET /api/books/?author=Shevchenko&price=1500        200
GET /api/books/?min_price=750&mzx_price=1400        200   ← одруківка mzx: параметр ігнорується, без помилки
GET /api/books/?min_price=750&max_price=1400        200
UnorderedObjectListWarning: Pagination may yield inconsistent results with an unordered object_list
```

`UnorderedObjectListWarning` — та сама пастка з розд. 6.3:
`Book.objects.all()` без `order_by`. Автор у викладача латиницею
(`Shevchenko`) — тому пастки з кирилицею (розд. 10.4) він не бачить.

### 11.3. Перевірка в нашій копії (сервер на 8027)

```
?min_price=200&max_price=250   → 5: Кобзар 250, Катерина 250, Борислав сміється 250, Лісова пісня 200, Тіні… 220
?author=Шевч&max_price=200     → 1: Гайдамаки 180
?title=кобз                    → 0  (!) у базі «Кобзар» з великої — SQLite icontains для кирилиці чутливий до регістру
```

Нюанси, на які ми наткнулися:

- Перший запит одразу після зміни `views.py` повернув `count 9` (фільтр
  «не працював»): сервер ще не перезавантажився автоперезавантажувачем.
  Після правки коду — секунду почекати.
- `curl` у Git Bash псує кирилицю в аргументах (`?author=Шевч` → 0);
  у URL її краще передавати вже закодованою (`%D0%A8...`). Браузер
  кодує сам.

### 11.4. `class Meta` у `BookFilter` (21:00)

```python
class BookFilter(django_filters.FilterSet):
    title = ...
    author = ...
    min_price = ...
    max_price = ...

    class Meta:
        model = Book
        fields = ['author', 'price']
```

А в `views.py` — `from .filters import BookFilter` (рядок 9; збігається
з нашим відновленням).

Які фільтри вийшли насправді (`BookFilter.base_filters`):

```
author     CharFilter    author  icontains   ← оголошений вручну, Meta його НЕ перезаписує
price      NumberFilter  price   exact       ← згенерований з Meta.fields
title      CharFilter    title   icontains
min_price  NumberFilter  price   gte
max_price  NumberFilter  price   lte
```

| Що дає `Meta` | Пояснення |
|---|---|
| `model = Book` | фільтр прив'язаний до моделі; DRF перевіряє, що `queryset` в'юхи — з тієї ж моделі |
| `fields = [...]` | для полів, **не** оголошених вручну, створює фільтр точного збігу: тут з'явився `?price=250` |
| `author` у `fields` | нічого не змінює — вже оголошений як `icontains`; ручне оголошення сильніше |

Перевірка:

```
?price=250                 → 3: Кобзар, Катерина, Борислав сміється
?price=250&author=Франко   → 1: Борислав сміється   (icontains — частина імені «Іван Франко»)
```

### 11.5. Викладач перевіряє `icontains` (21:03–21:05)

```
GET /api/books/?author=Shevc        200 12097
GET /api/books/?author=Shev1c       200 11689   ← нічого не знайдено (менший розмір сторінки)
GET /api/books/?author=hevc         200 12089
GET /api/books/?author=SHEvc        200 12097
GET /api/books/?author=SHEeevc      200 11689   ← нічого
GET /api/books/?author=SHEVCHEN     200 12121
GET /api/books/?author=SHEVCHEnko   200 12137
```

- Частина слова з будь-якого місця (`hevc`) — знаходить: `LIKE '%hevc%'`.
- Регістр не важливий (`SHEvc`, `SHEVCHEnko`) — бо **латиниця**. Для
  кирилиці в SQLite так не працює (розд. 10.4).
- «Не знайдено» — це теж `200` з `count: 0`, не `404`. Розмір відповіді
  (11689 проти 12097) — єдиний натяк у журналі.

О 21:10 викладач почав новий імпорт у `views.py`, рядок 3:
`from rest_framework.` — продовження далі.

## 12. Кастомний ендпоінт: `@action discount` (21:12, ще пишеться)

```python
from rest_framework import generics, viewsets, status        # status — наше припущення
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.decorators import action                 # новий рядок 3 (21:10)
...


class BookViewSet(viewsets.ModelViewSet):
    """ViewSet, який автоматично надає операції: list, create, retrieve, update, partial_update, destroy"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer
    filter_backends = (DjangoFilterBackend,)
    # filterset_fields = ('author', 'price')
    filterset_class = BookFilter
    throttle_classes = [AnonRateThrottle, UserRateThrottle]

    @action(detail=True, methods=['post'])
    def discount(self, request, pk=None):
        book = self.get_object()
        discount_percent = request.data.get('discount_percent')
        if not discount_percent:
            return Response(status=status.HTTP_400_BAD_REQUEST)
```

У викладача `status` підкреслено червоним (`!1`) — ще не імпортовано.
Ми додали `status` у перший імпорт; викладач, імовірно, зробить так
само. Метод не дописаний — продовження далі.

Підтвердилось: у викладача `filterset_fields` лишився закоментованим
(PyCharm над `@action` показує адресу `/api/books/{pk}/discount/`).

### 12.1. Що тут

| Рядок | Що робить |
|---|---|
| `@action(detail=True, ...)` | дія над **однією** книгою → адреса `books/<pk>/discount/`, ім'я `book-discount` |
| `methods=['post']` | лише POST (за замовчуванням `@action` — тільки GET); змінює дані — тому не GET |
| `pk=None` | router передає `pk` з адреси |
| `self.get_object()` | книга за `pk` + **фільтри й права**; немає → 404 |
| `request.data.get('discount_percent')` | тіло запиту (JSON чи форма), як `request.POST`, але для будь-якого формату |
| `Response(status=400)` | порожня відповідь з кодом 400 — клієнт не дізнається, що саме не так |

### 12.2. Пастки, видні вже зараз

- `if not discount_percent:` — **`0` теж «не»**: `{"discount_percent": 0}`
  дасть 400. Для «не передано» — `if discount_percent is None:`.
- Значення приходить як є: з форми — рядок `"10"`, з JSON — число або
  будь-що (`"abc"`, `-50`, `200`). Перед розрахунком — `float(...)` у
  `try` і перевірка меж 0–100.
- `Response(status=400)` без тіла — краще
  `Response({"error": "discount_percent is required"}, status=400)`.
- `get_object()` бере `filterset_class`: `POST /api/books/6/discount/?author=Франко`
  → 404 (розд. «PUT чи GET»).

### 12.3. Продовження `discount` (21:16)

```python
    @action(detail=True, methods=['post'])
    def discount(self, request, pk=None):
        book = self.get_object()
        discount_percent = request.data.get('discount_percent')
        if not discount_percent:
            return Response({
                "error": "Please, enter a discount percent"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            discount_percent = float(discount_percent)
        except ValueError:
            return Response({
                "error": "Please, enter a valid discount percent"},
                status=status.HTTP_400_BAD_REQUEST
            )
        old_price = book.price
        discount_amount = old_price * (decimal_percent := discount_percent / 100)
```

Рядки 42–45 на екрані сховані; за нумерацією перший `return` тепер з
тілом `{"error": ...}` — як другий.

| Що | Пояснення |
|---|---|
| `try: float(...)` / `except ValueError` | `"abc"` → 400 «enter a valid discount percent» замість падіння 500 |
| `:=` («морж», Python 3.8+) | присвоює **і** повертає значення всередині виразу: `decimal_percent` = 0.1 і одразу множиться |

Дужки `Response({ ... },` стоять незвично: `{` відкрито на одному рядку,
`}` закрито після `"error"`, а `status=` — уже другий аргумент
`Response`. Працює, але читається важко; звичніше:

```python
return Response(
    {"error": "Please, enter a discount percent"},
    status=status.HTTP_400_BAD_REQUEST,
)
```

### 12.4. Пастка: `Decimal * float` → `TypeError`

`book.price` — `DecimalField` → `Decimal('250.00')`, а `discount_percent`
після `float()` — `float`. Python їх не множить:

```
>>> Decimal('250.00') * 0.1
TypeError: unsupported operand type(s) for *: 'decimal.Decimal' and 'float'
```

Перевірено в нашому venv. На запиті `POST /api/books/6/discount/` з
`{"discount_percent": 10}` це дасть **500**. `float` уникали навмисно:
`0.1` у float неточне, а гроші рахують у `Decimal`.

Виправлення — рахувати в `Decimal`:

```python
from decimal import Decimal, InvalidOperation

try:
    discount_percent = Decimal(str(discount_percent))
except InvalidOperation:
    return Response(...)

discount_amount = old_price * discount_percent / 100
```

### 12.5. Виправлено в нашій копії

```python
from decimal import Decimal, InvalidOperation
...
        try:
            discount_percent = Decimal(str(discount_percent))
        except InvalidOperation:
            return Response(...)
```

- `str(...)` перед `Decimal`: з JSON може прийти float `12.5`, а
  `Decimal(12.5)` тягне неточність float; через рядок — рівно `12.5`.
- `Decimal("abc")` кидає **`InvalidOperation`**, а не `ValueError` —
  тому змінено й `except`.

Перевірка:

```
Decimal('250.00') * (Decimal(str(10)) / 100)    → 25.000
... '10'                                        → 25.000
... 12.5                                        → 31.25000
... 'abc'                                       → InvalidOperation → 400

POST /api/books/6/discount/  {}                          → 400 {"error":"Please, enter a discount percent"}
POST /api/books/6/discount/  {"discount_percent":"abc"}  → 400 {"error":"Please, enter a valid discount percent"}
```

Гілка з правильною знижкою поки нічого не повертає (метод не дописаний)
— DRF на ній упаде з `AssertionError` (`Expected a Response ... but
received <class 'NoneType'>`). Чекаємо продовження.

У викладача лишився `float` — у нього буде 500 `TypeError`.

## 13. Наш варіант (не як у викладача): колонка «знижка» в `Book`

Завдання: знижку **зберігати**, ціну **не міняти**, фільтри — працюють і
по знижці, і по ціні зі знижкою. Викладач рахує `discount_amount` у
в'юсі; ми зберігаємо відсоток у моделі, а ціну зі знижкою обчислюємо.

### 13.1. Модель (`books/models.py`) + міграція `0003_book_discount`

```python
from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator


class Book(models.Model):
    ...
    discount = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name="Знижка, %",
    )

    @property
    def final_price(self) -> Decimal:
        """Ціна зі знижкою."""
        return (self.price * (100 - self.discount) / 100).quantize(Decimal("0.01"))
```

- `discount` — **відсоток**, а не сума: при зміні ціни знижка лишається
  правильною. `default=0` — старі книги без знижки.
- `max_digits=5, decimal_places=2` — до `100.00`.
- `final_price` не зберігається в БД — рахується з `price` і `discount`,
  тому не може «розійтися» з ними. `quantize("0.01")` — до копійок.

### 13.2. Серіалізатор

```python
class BookSerializer(serializers.ModelSerializer):
    final_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Book
        fields = ["id", "title", "author", "description", "price", "discount", "final_price", "published_date", "created_at"]
        read_only_fields = ["id", "created_at", "discount"]
```

`discount` — **лише для читання**: змінюється тільки через
`POST .../discount/` з перевірками; `PATCH {"discount": 50}` його
мовчки ігнорує (перевірено тестом).

### 13.3. Дія `discount` (`books/views.py`)

```python
    @action(detail=True, methods=['post'])
    def discount(self, request, pk=None):
        book = self.get_object()
        discount_percent = request.data.get('discount_percent')
        if discount_percent is None or discount_percent == "":
            return Response({...: "Please, enter a discount percent"}, status=400)

        try:
            discount_percent = Decimal(str(discount_percent))
        except InvalidOperation:
            return Response({...: "Please, enter a valid discount percent"}, status=400)

        if not discount_percent.is_finite() or not 0 <= discount_percent <= 100:
            return Response({...: "Discount percent must be between 0 and 100"}, status=400)

        book.discount = discount_percent
        book.save(update_fields=["discount"])
        book.refresh_from_db()
        return Response(self.get_serializer(book).data)
```

| Відмінність від викладача | Чому |
|---|---|
| `is None or == ""` замість `not` | `0` — законна знижка: **знімає** її |
| `Decimal`, `InvalidOperation` | гроші без float (розд. 12.4) |
| `is_finite()` | `Decimal("NaN")` пройшов би `Decimal(...)`, а порівняння `0 <= NaN` кидає `InvalidOperation` → 500 |
| межі 0–100 | валідатори моделі самі на `save()` **не** запускаються |
| `save(update_fields=[...])` | оновлює одну колонку, не перезаписує решту |
| `refresh_from_db()` | після запису `12.5` в об'єкті — `Decimal("12.5")`, з БД — `12.50` |
| повертає книгу через серіалізатор | клієнт одразу бачить `price`, `discount`, `final_price` |

Також `queryset = Book.objects.order_by("id")` — прибрано
`UnorderedObjectListWarning` (розд. 6.3).

### 13.4. Фільтри (`books/filters.py`)

```python
    min_discount = django_filters.NumberFilter(field_name='discount', lookup_expr='gte')
    max_discount = django_filters.NumberFilter(field_name='discount', lookup_expr='lte')
    has_discount = django_filters.BooleanFilter(method='filter_has_discount')
    min_final_price = django_filters.NumberFilter(method='filter_min_final_price')
    max_final_price = django_filters.NumberFilter(method='filter_max_final_price')

    @staticmethod
    def with_final_price(queryset):
        """Ціна зі знижкою."""
        return queryset.alias(
            final_price_db=ExpressionWrapper(
                F('price') * (100 - F('discount')) / 100,
                output_field=DecimalField(max_digits=10, decimal_places=2),
            )
        )

    def filter_has_discount(self, queryset, name, value):
        """Є знижка."""
        return queryset.filter(discount__gt=0) if value else queryset.filter(discount=0)

    def filter_min_final_price(self, queryset, name, value):
        """Від ціни."""
        return self.with_final_price(queryset).filter(final_price_db__gte=value)

    def filter_max_final_price(self, queryset, name, value):
        """До ціни."""
        return self.with_final_price(queryset).filter(final_price_db__lte=value)
```

- `@property final_price` у БД не існує — за ним **не можна**
  `filter(final_price__lte=...)`. Тому та сама формула ще раз, але в SQL:
  `F('price') * (100 - F('discount')) / 100`.
- `alias()` (Django 3.2+) — як `annotate()`, але значення не
  підставляється в об'єкти: лише для `filter`/`order_by`. З `annotate`
  ім'я `final_price` конфліктувало б з `@property` (`can't set attribute`),
  тому в SQL ім'я `final_price_db`.
- `method='...'` — свій фільтр: django-filter передає `queryset`, ім'я і
  вже перетворене значення (`True`/`False`, `Decimal`).
- `price`, `min_price`, `max_price` лишились — фільтрують **стару ціну**.

### 13.5. Перевірка

Тести `books/tests.py` (6, усі зелені): знижка зберігається, а ціна ні;
`"12.5"` → `218.75`; `0` знімає знижку; `{}`, `"abc"`, `150`, `-5`,
`"NaN"` → 400 і знижка не змінилась; `PATCH discount` ігнорується;
фільтри `has_discount`, `min_discount`, `min/max_final_price` і їх
комбінація з `max_price`. У тестах `cache.clear()` — скидає лічильник
тротлінгу (5/хв).

На живому сервері:

```
POST /api/books/6/discount/ {"discount_percent": 10}
→ {"id":6,"title":"Кобзар","price":"250.00","discount":"10.00","final_price":"225.00",...}

POST /api/books/9/discount/ {"discount_percent": 25}
→ {"id":9,"title":"Захар Беркут","price":"300.00","discount":"25.00","final_price":"225.00",...}

GET /api/books/?has_discount=true&max_final_price=230
→ count 2: Кобзар (250 → 225), Захар Беркут (300 → 225)
```

### 13.6. Побічне: впав тест уроку 26

`products.tests.ProductViewSetTests.test_list` — `4 != 1`: глобальна
пагінація (розд. 6) зробила відповідь словником з 4 ключами, а тест
рахує `len(response.data)`. Треба `len(response.data["results"])`.

### 13.7. Як у 1С

`discount` — реквізит «Знижка, %», `final_price` — як обчислюване поле
в запиті/формі (`Цена * (100 - Скидка) / 100`), а не реквізит, тому не
розходиться з ціною. `alias` + `filter` — відбір за обчислюваним полем
запиту.

## 14. Завдання викладача: категорії, вкладений серіалізатор, фільтри, два `@action` (21:33)

Умова (з чату заняття):

1. Модель `Category` (`name` — CharField 100, унікальна; `description` —
   необов'язкове); `Book` → `Category` через `ForeignKey(related_name='books',
   null=True, blank=True)`; міграції, адмінка.
2. `CategorySerializer`; `BookDetailSerializer` показує категорію
   вкладеним об'єктом (а при створенні/оновленні — назву через валідацію).
3. `BookFilter`: за назвою або ID категорії, за діапазоном дат
   (`published_date__gte`, `published_date__lte`).
4. `@action(detail=True, methods=['patch']) update_price` — нова ціна, не
   від'ємна; `@action(detail=False, methods=['get']) statistics_by_category`
   — кількість книг і середня ціна для кожної категорії.

Код — у стилі викладача (`Response({"error": ...}, status=...)`, одинарні
лапки в аргументах, docstring одним рядком).

### 14.1. Модель і адмінка (міграція `0004_category_book_category`)

```python
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Назва")
    description = models.TextField(blank=True, verbose_name="Опис")

    def __str__(self):
        return self.name


class Book(models.Model):
    ...
    published_date = models.DateTimeField(verbose_name="Дата публікації")
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        related_name='books',
        null=True,
        blank=True,
        verbose_name="Категорія"
    )
```

```python
@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'price', 'published_date', 'created_at')
    search_fields = ('title', 'author')
    list_filter = ('published_date', 'category')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)
```

- `Category` стоїть **вище** `Book` — щоб писати `ForeignKey(Category, ...)`
  без лапок.
- `on_delete=SET_NULL` — категорію видалили, книги лишаються «без
  категорії». `CASCADE` знищив би книги разом з категорією.
- `related_name='books'` — тут правильно (на відміну від `Review`,
  розд. 3.2): `category.books.all()`, а в запитах — `Count("books")`,
  `books__price`.
- `null=True` — у БД може бути `NULL`; `blank=True` — в адмінці/формі
  поле можна лишити порожнім. Потрібні обидва.

### 14.2. Серіалізатори

```python
class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class BookDetailSerializer(serializers.ModelSerializer):
    reviews = ReviewSerializer(many=True, read_only=True)
    category = CategorySerializer(read_only=True)
    category_name = serializers.CharField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Book
        fields = ["id", "title", "author", "description", "price", "published_date", "category", "category_name", "reviews"]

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
```

| Поле | Читання (GET) | Запис (POST/PUT/PATCH) |
|---|---|---|
| `category` | `{"id": 2, "name": "Проза", "description": "..."}` | ігнорується (`read_only`) |
| `category_name` | не показується (`write_only`) | `"Проза"` → об'єкт `Category`; `null` → без категорії |

- `validate_<поле>` — валідація одного поля: DRF викликає її сама, а що
  вона **поверне**, те й піде у `validated_data`. Тут повертаємо не
  рядок, а об'єкт `Category`.
- Немає такої категорії → `400 {"category_name": ["Category 'Horror' does not exist"]}`.
- `create`/`update`: моделі `Book` поле `category_name` невідоме, тому
  перекладаємо його в `category`.
- `if 'category_name' in validated_data` — щоб `PATCH {"title": ...}`
  **не скидав** категорію (поля немає в запиті → не чіпаємо).

У ViewSet — різні серіалізатори на різні дії:

```python
    def get_serializer_class(self):
        if self.action in ('retrieve', 'create', 'update', 'partial_update'):
            return BookDetailSerializer
        return BookSerializer
```

Список (`list`) лишився «легким» `BookSerializer` (зі знижкою), одна
книга і запис — детальний.

### 14.3. Фільтри (`BookFilter.Meta.fields` став словником)

```python
    class Meta:
        model = Book
        fields = {
            'author': ['exact'],
            'price': ['exact'],
            'category': ['exact'],
            'category__name': ['exact', 'icontains'],
            'published_date': ['gte', 'lte'],
        }
```

Параметри — рівно як в умові:

| Параметр | Що |
|---|---|
| `?category=2` | за ID категорії |
| `?category__name=Проза` | за назвою (точно) |
| `?category__name__icontains=проз` | частина назви (кирилиця в SQLite — з регістром, розд. 10.4) |
| `?published_date__gte=1880-01-01&published_date__lte=1890-12-31` | діапазон дат, межі включно |

- Для `exact` ім'я параметра — без суфікса (`category__name`), для решти
  — `поле__lookup`.
- `author` у словнику нічого не змінює — оголошений вручну як `icontains`.
- `published_date` — `DateTimeField`, але дату без часу `1883-01-01` він
  приймає (як `1883-01-01 00:00`).

### 14.4. `update_price`

```python
    @action(detail=True, methods=['patch'])
    def update_price(self, request, pk=None):
        """Зміна ціни книги (PATCH), ціна не може бути від'ємною"""
        book = self.get_object()
        new_price = request.data.get('price')
        if new_price is None or new_price == "":
            return Response({"error": "Please, enter a price"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            new_price = Decimal(str(new_price))
        except InvalidOperation:
            return Response({"error": "Please, enter a valid price"}, status=status.HTTP_400_BAD_REQUEST)
        if not new_price.is_finite():
            return Response({"error": "Please, enter a valid price"}, status=status.HTTP_400_BAD_REQUEST)
        if new_price < 0:
            return Response({"error": "Price can not be negative"}, status=status.HTTP_400_BAD_REQUEST)
        if new_price >= 10 ** 8:
            return Response({"error": "Price is too large"}, status=status.HTTP_400_BAD_REQUEST)

        old_price = book.price
        book.price = new_price
        book.save(update_fields=["price"])
        book.refresh_from_db()
        return Response({
            "status": "success",
            "old_price": old_price,
            "new_price": book.price,
            "book": BookSerializer(book).data
        })
```

(У файлі кожен `Response({...` розбитий на рядки, як у викладача в
`discount`.)

- Адреса `PATCH /api/books/<pk>/update_price/`; інший метод → `405`.
- `0` — дозволено (ціна «не від'ємна», а не «додатна»).
- `10 ** 8`: `max_digits=10, decimal_places=2` → максимум `99999999.99`;
  більше — помилка при записі в БД (500).
- `BookSerializer(book)` — щоб у відповіді були `discount` і `final_price`.

### 14.5. `statistics_by_category`

```python
    @action(detail=False, methods=['get'])
    def statistics_by_category(self, request):
        """Кількість книг та середня ціна для кожної категорії (GET)"""
        stats = Category.objects.annotate(
            total_books=Count("books"),
            average_price=Avg("books__price"),
        ).values("id", "name", "total_books", "average_price").order_by("name")
        return Response({
            "status": "success",
            "data": list(stats)
        })
```

- `annotate` (не `aggregate`, як у `LibraryStatsAPIView`): значення
  **для кожної** категорії — `GROUP BY`.
- Від `Category` через `related_name='books'` — тому в результаті є й
  категорії **без книг** (`total_books: 0`, `average_price: null`). Від
  `Book.objects.values("category__name")` порожніх не було б, зате була б
  група `null` — книги без категорії.
- `detail=False` → `/api/books/statistics_by_category/`. Router ставить
  list-дії **перед** `books/<pk>/`, тож `statistics_by_category` не
  сприймається як `pk`.

### 14.6. Перевірка

Тести `books/tests.py` — **16, усі зелені** (6 знижки + 10 категорій):
вкладений об'єкт; створення з `category_name`; невідома категорія → 400;
`PATCH` зміна / `null` / без поля — не скидає; 6 комбінацій фільтрів;
`update_price` — нова ціна, `0` можна, `{}`/`abc`/`-1`/`NaN`/`10**9` → 400,
`POST` → 405; статистика і порожня категорія.

Старий тест знижки довелося змінити: `PATCH` тепер відповідає
`BookDetailSerializer`, де `discount` немає — перевіряємо базу.

Живий сервер (Поезія — Кобзар, Гайдамаки, Катерина; Проза — Захар
Беркут, Борислав сміється, Тіні забутих предків; Драма — Лісова пісня;
Фантастика — порожня; два «Хз» без категорії):

```
GET /api/books/statistics_by_category/
{"status": "success", "data": [
  {"id": 3, "name": "Драма",      "total_books": 1, "average_price": 200.0},
  {"id": 1, "name": "Поезія",     "total_books": 3, "average_price": 226.666666666667},
  {"id": 2, "name": "Проза",      "total_books": 3, "average_price": 256.666666666667},
  {"id": 4, "name": "Фантастика", "total_books": 0, "average_price": null}]}

GET /api/books/9/
{"id": 9, "title": "Захар Беркут", ..., "category": {"id": 2, "name": "Проза", "description": "Повісті та романи"}}

GET /api/books/?category__name=Проза&published_date__gte=1883-01-01
→ 2: Захар Беркут (1883), Тіні забутих предків (1911)

PATCH /api/books/7/update_price/ {"price": -5}
→ 400 {"error": "Price can not be negative"}
```

### 14.7. Що помічено

- `average_price` — довгий хвіст `226.666666666667` (Avg по Decimal у
  SQLite → float). Можна округлити: `Round(Avg(...), 2)` з
  `django.db.models.functions`.
- У `GET /api/books/9/` **не було `reviews`** — тиха пастка з розд. 4.2.
  Виправлено в розд. 15.
- `statistics_by_category` теж під тротлінгом `5/minute`.

### 14.8. Як у 1С

`Category` — довідник «Категорії», `Book.category` — реквізит типу
`СправочникСсылка.Категории`; `SET_NULL` — при видаленні категорії в
книгах стає порожнє посилання. `statistics_by_category` — запит
`ВЫБРАТЬ Категории.Наименование, КОЛИЧЕСТВО(Книги.Ссылка), СРЕДНЕЕ(Книги.Цена)
ИЗ Справочник.Категории ЛЕВОЕ СОЕДИНЕНИЕ Справочник.Книги ... СГРУППИРОВАТЬ ПО`
— ліве з'єднання, тому порожні категорії теж у результаті.

## 15. Виправлено: відгуки в `BookDetailSerializer` (`related_name='reviews'`)

```python
class Review(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews', verbose_name='Книга')
```

Міграція `0005_alter_review_book` (`~ Alter field book on review`) — у
БД нічого не змінюється, лише стан моделі (`related_name` і
`verbose_name` живуть у Python). `verbose_name='reviews'` замінено на
нормальний підпис «Книга».

Тепер `book.reviews.all()` існує, і вкладений
`reviews = ReviewSerializer(many=True, read_only=True)` бачить відгуки:

```
GET /api/books/6/
"reviews": [
  {"id": 1, "author_name": "Іван",  "text": "Класика, перечитую щороку", "rating": 5, ...},
  {"id": 2, "author_name": "Олена", "text": "Гарне видання",             "rating": 4, ...}
]
```

Книга без відгуків → `"reviews": []` (раніше поля не було взагалі).

Ще додано:

- `ReviewAdmin` в `books/admin.py` (`list_display = ('book', 'author_name', 'rating', 'created_at')`,
  фільтр за `rating`) — відгуки можна додавати в адмінці.
- Тест `test_detail_reviews` — **17 тестів, усі зелені**.
- Демо-відгуки (скриптом): Кобзар — Іван 5, Олена 4; Захар Беркут —
  Петро 5; Лісова пісня — Марія 4.

Урок: `read_only`-поле, якого немає в об'єкті, DRF **мовчки пропускає**
— якщо поле «не з'являється», першим ділом перевірити, чи існує
атрибут (`book.reviews`) у shell/тесті.

## 16. Дані для демонстрації: категорії в усіх книгах

Без категорії лишались дві книги «Хз» (id 4, 5) — віднесено до
«Фантастика» (скриптом, `filter(category__isnull=True).update(...)`):

| Категорія | Книги | Кількість | Середня ціна |
|---|---|---|---|
| Драма | Лісова пісня | 1 | 200.00 |
| Поезія | Кобзар, Гайдамаки, Катерина | 3 | 226.67 |
| Проза | Захар Беркут, Борислав сміється, Тіні забутих предків | 3 | 256.67 |
| Фантастика | Хз, Хз | 2 | 100000.00 |

Порожніх категорій більше немає — випадок `total_books: 0` лишився лише
в тесті `test_empty_category_in_statistics`. Змінити категорію книги —
в адмінці або `PATCH /api/books/<id>/ {"category_name": "Проза"}`.

---

## 17. Підсумок уроку 27

### 17.1. Що зроблено в `core1`

```
APIView            LibraryStatsAPIView: GET /api/stats/ — aggregate(Count, Avg), Response без серіалізатора
Review             модель відгуків, вкладений ReviewSerializer у BookDetailSerializer (related_name='reviews')
пагінація          DEFAULT_PAGINATION_CLASS + PAGE_SIZE 5 → {count, next, previous, results}
django-filter      DjangoFilterBackend, filterset_fields → свій BookFilter (filterset_class)
знижка (наше)      Book.discount + @property final_price, POST /books/<pk>/discount/, фільтри по знижці
Category           ForeignKey(SET_NULL, related_name='books'), CategorySerializer, category_name на запис
@action            discount (POST), update_price (PATCH), statistics_by_category (GET, detail=False)
тести              books/tests.py — 17, усі зелені
```

Міграції `books`: `0002_review`, `0003_book_discount`,
`0004_category_book_category`, `0005_alter_review_book`.

### 17.2. Помилки викладача, які ми помітили

| Розділ | Що | Наслідок | У нас |
|---|---|---|---|
| 3.2, 4.2 | `ForeignKey(..., verbose_name='reviews')` замість `related_name` | `reviews` мовчки зникає з відповіді | виправлено (15) |
| 8 | `filter_fields` замість `filterset_fields` | фільтр мовчки вимкнений | виправлено (8.2) |
| 12.4 | `Decimal * float` у `discount` | 500 `TypeError` | виправлено (12.5, 13) |
| 12.2 | `if not discount_percent` | знижка `0` → 400 | `is None` (13.3) |
| 11.2 | `mzx_price` (одрук у запиті) | параметр ігнорується без помилки | — |
| 6.3, 11.2 | `Book.objects.all()` + пагінація | `UnorderedObjectListWarning` | `order_by("id")` (13.3) |

### 17.3. Тихі пастки уроку (усі — «без помилки»)

- `read_only`-поле, якого немає в об'єкті, DRF пропускає (4.2).
- Невідомий параметр фільтра ігнорується: `?price=1` без `filterset_fields`,
  `?mzx_price=`, `?has_discount>10` (7.3, 11.2, розд. «Не працює фільтр»).
- SQLite `icontains` для кирилиці чутливий до регістру (10.4).
- Два `runserver` на одному порту в Windows — запити йдуть першому (8.4).
- Тротлінг `5/minute` для анонімних — у браузері швидко 429 (6, 9).

### 17.4. Питання для самоперевірки

1. Чим `APIView` відрізняється від `GenericAPIView` і `ModelViewSet`?
   Чому `/api/stats/` не пагінується?
2. Як виглядає відповідь списку з `PageNumberPagination`? Що
   ламається в старих тестах?
3. Чим `filterset_fields` (кортеж), `filterset_fields` (словник) і
   `filterset_class` відрізняються? Що перемагає, якщо задано обидва?
4. Як зробити фільтр за полем, якого немає в БД (`final_price`)?
5. `@action(detail=True)` і `@action(detail=False)` — які адреси й імена
   створить router?
6. Навіщо `CategorySerializer(read_only=True)` поруч із
   `category_name = CharField(write_only=True)`?
7. Чому `related_name` важливий для вкладеного серіалізатора і для
   `Count("books")`?
8. Чому гроші — `Decimal`, а не `float`? Що буде з `Decimal("NaN")`?

### 17.5. Запуск

```
cd "D:\PY\Урок 27\практика\core1"
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py runserver 8027
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py test books
```

Порт 8027 — бо 8000 у Windows може бути зайнятий старим сервером
уроку 26 (розд. 8.4).
