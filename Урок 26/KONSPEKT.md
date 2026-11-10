# Урок 26 — Django REST Framework (DRF): базовий CRUD з ViewSet та generics

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 25 — Practical AI for Python Developers

### 0.1. Що було

```
ШІ як прискорювач          — пише чернетку, пояснює, шукає помилки; відповідальність на розробнику
CV, NLP                    — з чим працює модель: зображення, текст
AI ⊃ ML ⊃ DL ⊃ GAI         — вкладені поняття: від «розумної програми» до генерації
GAI, PAI, TAI              — що робить система: генерує, передбачає, діє за завданням
LLM                        — мовна модель: вгадує наступний токен за контекстом
токен, контекст, температура — одиниці тексту, «пам'ять» запиту, ступінь випадковості
слабкий і чіткий промпт    — роль, контекст, завдання, формат відповіді, обмеження
перевірка результату       — код від моделі запускають, читають і тестують, як чужий
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| Відповідь моделі | недовірені дані: перевіряти, як дані з форми користувача |
| Промпт | що саме, для кого, у якому форматі, що не можна |
| Код від ШІ | прочитати, запустити, покрити тестом; не вставляти наосліп |
| API-ключ | лише у змінних оточення / `.env`, не в коді й не в git |
| Тести з моделлю | мок перевіряє наш код навколо моделі, а не якість відповідей |
| Галюцинація | модель може впевнено написати неправду |
| Вибір моделі | під задачу: текст, зображення, передбачення — різні моделі |

### 0.3. Питання для самоперевірки

1. Чому відповідь LLM не можна записувати в базу без перевірки?
2. Чим слабкий промпт відрізняється від чіткого? Що в ньому додається?
3. Чим ML відрізняється від DL, а GAI від решти?
4. Чому `assert answer == "..."` на живій моделі ненадійний?

### 0.4. Місток до уроку 26 — з моделлю говорили JSON-ом, тепер так говорить наш сайт

На уроці 25 наш код був **клієнтом**: надсилав запит до чужого API і
отримував JSON. Сьогодні міняємося ролями: **наш** Django-проєкт стає
сервером API, а клієнтом буде будь-хто — мобільний застосунок, інший
сервіс, фронтенд, навіть ШІ-агент.

У тестах уроку 24 DRF уже мигнув: `APIClient`, серіалізатор, JWT. Тепер
розбираємо його як тему.

| Що вже знаємо | Де знадобиться в DRF |
|---|---|
| моделі, `ModelForm` (уроки 11–12) | `ModelSerializer` — те саме, але в JSON |
| FBV і CBV, міксини (урок 13) | `generics` і `ViewSet` — готові класи з міксинів |
| `urls.py`, `path`, `reverse` | `router` сам будує маршрути для `ViewSet` |
| авторизація, права (урок 16) | `permission_classes`, `authentication_classes` |
| пагінація (урок 13) | `PageNumberPagination` у налаштуваннях DRF |
| `APIClient`, JWT (урок 24) | перевірка CRUD-ендпоїнтів тестами |

### 0.5. Як у 1С

| Python / DRF | 1С |
|---|---|
| `Serializer` | структура обміну / схема XDTO: які поля й типи ходять назовні |
| `ViewSet` | HTTP-сервіс: набір обробників для одного ресурсу |
| `router` | шаблони URL у HTTP-сервісі |
| CRUD | створити / прочитати / записати / видалити елемент довідника |
| `permission_classes` | права доступу ролей |

---

## 1. Що таке REST (питання на занятті)

**REST** (Representational State Transfer) — це не бібліотека і не
протокол, а **набір правил**, як будувати API поверх HTTP. API, що
дотримується цих правил, називають **RESTful**.

Головна ідея: у системі є **ресурси** (книга, замовлення, користувач).
Кожен ресурс має **адресу (URL)**, а що з ним зробити — каже **метод
HTTP**. Ресурс передають клієнту як **представлення** (найчастіше JSON).

### 1.1. Ресурс + метод = дія

| Метод | Адреса | Що робить | CRUD | Успішний код |
|---|---|---|---|---|
| `GET` | `/api/books/` | список книг | Read | 200 |
| `POST` | `/api/books/` | створити книгу | Create | 201 |
| `GET` | `/api/books/5/` | одна книга | Read | 200 |
| `PUT` | `/api/books/5/` | замінити книгу цілком | Update | 200 |
| `PATCH` | `/api/books/5/` | змінити частину полів | Update | 200 |
| `DELETE` | `/api/books/5/` | видалити книгу | Delete | 204 |

Порівняйте з «неправильним» стилем, де дія зашита в адресу:
`/get_book?id=5`, `/delete_book?id=5`. У REST адреса — **іменник**
(`/books/5/`), а дієслово — це метод.

### 1.2. Приклад обміну

```
GET /api/books/5/
Accept: application/json

200 OK
Content-Type: application/json

{"id": 5, "title": "Кобзар", "price": "250.00"}
```

### 1.3. Принципи REST

| Принцип | Що означає |
|---|---|
| Клієнт — сервер | клієнт не знає, як сервер зберігає дані; сервер не знає, як їх показують |
| **Stateless** (без стану) | кожен запит містить усе потрібне (токен, параметри); сервер не пам'ятає попередніх запитів |
| Єдиний інтерфейс | однакові правила для всіх ресурсів: URL, методи, коди відповіді |
| Представлення | ресурс і його JSON — різні речі: у базі рядок, назовні — JSON |
| Кешування | відповіді `GET` можна кешувати |

Через **stateless** в API замість сесій і cookie з уроку 16 використовують
**токен** (JWT, як в уроці 24): клієнт надсилає його в кожному запиті
заголовком `Authorization: Bearer ...`.

### 1.4. Безпечні та ідемпотентні методи

| Метод | Змінює дані? | Ідемпотентний? |
|---|---|---|
| `GET` | ні | так |
| `PUT` | так | так — другий такий самий запит не змінить результат |
| `DELETE` | так | так — після першого видалення далі вже нічого не лишилось |
| `POST` | так | **ні** — кожен запит створює новий запис |
| `PATCH` | так | зазвичай ні (залежить від змісту) |

Практична користь: якщо відповідь на `PUT` не дійшла через збій мережі,
запит можна безпечно повторити. З `POST` так не вийде: матимете дубль.

### 1.5. Коди відповіді

| Код | Коли |
|---|---|
| 200 OK | успішне читання або зміна |
| 201 Created | створено (`POST`) |
| 204 No Content | видалено, тіла відповіді немає |
| 400 Bad Request | не пройшла валідація |
| 401 Unauthorized | не передали токен або він хибний |
| 403 Forbidden | токен є, але прав немає |
| 404 Not Found | ресурсу немає |
| 500 | помилка на сервері |

### 1.6. REST і DRF

DRF бере правила REST на себе:

- `ModelSerializer` перетворює модель на JSON і назад та перевіряє дані;
- `generics` / `ViewSet` самі обирають дію за методом HTTP;
- `router` будує адреси `/books/` і `/books/5/`;
- правильні коди (201, 204, 400, 404) DRF ставить сам.

### 1.7. REST — не єдиний спосіб

REST — найпоширеніший, але є й інші: **GraphQL** (клієнт сам обирає
поля), **gRPC** (бінарний, швидкий, для зв'язку сервісів), **SOAP**
(старий, на XML). У 1С SOAP знайомий як веб-сервіси; HTTP-сервіси
1С найчастіше роблять у стилі REST.

### 1.8. Як у 1С

| REST | 1С |
|---|---|
| ресурс | довідник / документ |
| URL ресурсу | шаблон URL HTTP-сервісу: `/books/{id}` |
| метод `GET`/`POST`/`PUT`/`DELETE` | обробник методу в шаблоні URL HTTP-сервісу |
| JSON-представлення | `ЗаписатьJSON` зі структури або `Соответствие` |
| stateless | у HTTP-сервісі немає сеансу користувача між запитами; авторизація — у кожному |
| код 404 / 400 | `Ответ.КодСостояния = 404` |

### 1.9. Питання для самоперевірки

1. Чому адреса REST — іменник, а дію задає метод?
2. Що означає stateless і чому через нього в API використовують токен?
3. Чим `PUT` відрізняється від `PATCH`? Який із них ідемпотентний?
4. Чому повторити `POST` небезпечніше, ніж `PUT`?
5. Який код поверне DRF після успішного `DELETE`?

---

## 2. Практика: проєкт core1 і застосунок books

Проєкт викладача — `core1` (PyCharm, Python 3.11, свій `.venv`). У корені:
пакет `core1`, папка `templates`, `manage.py`. Повторено в
`Урок 26/практика/core1`.

### 2.1. Команди

```
django-admin startproject core1 .     # проєкт; крапка — у поточну папку
mkdir templates                       # шаблони поза застосунками
python manage.py startapp books       # застосунок books
```

`startapp books` створює: `models.py`, `views.py`, `admin.py`,
`apps.py`, `tests.py`, `migrations/`.

### 2.2. Нюанси

- Застосунок ще **не підключений**: його треба додати в
  `INSTALLED_APPS` (`'books'`), інакше Django його не бачить, а міграції
  не створяться.
- Для DRF додаємо ще `'rest_framework'` (після `pip install
  djangorestframework`).
- Як у 1С: `startapp` — це як створити новий підсистемний
  розділ конфігурації; поки його не включено в склад, він не працює.

---

## 3. Підключення books і rest_framework, migrate

На скриншоті викладача `INSTALLED_APPS` такий (рядки 33–40):

```python
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "books",
    "rest_framework",
]
```

Потім `python manage.py migrate` — застосувались міграції `auth`
(0001–0012), `contenttypes`, `sessions`.

### 3.1. Нюанси

- Порядок: свій застосунок `books`, потім сторонній `rest_framework`.
- У списку **немає** `django.contrib.admin` — адмінку викладач
  прибрав (як і в уроці 24, див. 0.3). Тому в `core1/urls.py` теж
  прибрано `path("admin/", admin.site.urls)` та `import admin`: без
  застосунку `admin` проєкт падає з
  `LookupError: No installed app with label 'admin'`.
- Міграції `admin.*` у виводі відсутні — це підтверджує, що адмінки нема.
- Сторінка `/admin/` недоступна; дані дивимось через API.

---

## 4. Модель Book (books/models.py)

Викладач пише модель `Book` поетапно. Стан на 20:03:

```python
from django.db import models


class Book(models.Model):
    title = models.CharField(max_length=100, verbose_name="Назва")
    author = models.CharField(max_length=100, verbose_name="Автор")
    description = models.TextField(blank=True, verbose_name="Опис")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Ціна")
    published_date = models.DateTimeField(verbose_name="Дата публікації")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")

    def __str__(self):
        ...  # викладач ще не дописав тіло
```

Метод `__str__` на скриншоті тільки розпочато (курсор у тілі), тому в
`models.py` його ще нема: порожнє тіло було б синтаксичною помилкою.
Рядки `price` довші за 79 символів — так у викладача, перенесено як є.

### 4.1. Поля

| Поле | Що означає |
|---|---|
| `CharField(max_length=100)` | короткий рядок, обмеження довжини обов'язкове |
| `TextField(blank=True)` | довгий текст; `blank=True` — у формі й серіалізаторі можна лишити порожнім |
| `DecimalField(max_digits=10, decimal_places=2, default=0)` | гроші: до 10 цифр, з них 2 після коми; без похибок `float` |
| `DateTimeField` | дата й час публікації; значення задає користувач |
| `DateTimeField(auto_now_add=True)` | ставиться **один раз при створенні**, потім не змінюється; у формі поле не редагується |

- `verbose_name` — підпис для людини; у JSON API ключ — ім'я поля
  (`title`, `price`).
- `blank=True` — про **валідацію** (порожнє можна), не про базу: для
  `TextField` порожній рядок `""` зберігається, `NULL` не потрібен.
- Ціну тримаємо в `DecimalField`, а не `FloatField`: `0.1 + 0.2` у
  `float` дає `0.30000000000000004`. У DRF Decimal віддається в JSON
  **рядком**: `"250.00"`.
- Як у 1С: реквізити довідника «Книги» — Строка(100), Строка(100),
  Строка(0) неогр., Число(10,2), Дата, Дата; `created_at` — як дата
  створення, що ставиться автоматично при записі.

---

## 5. Адмінка для Book (books/admin.py)

Стан на 20:10 (адмінка вже запущена в браузері, у терміналі видно
запити `/static/admin/...`):

```python
from django.contrib import admin
from .models import Book


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'price', 'published_date', 'created_at')
    search_fields = ('title', 'author')
    list_filter = ('published_date',)
```

Фільтр — саме `'published_date'`, як ми й припускали. Після `list_filter`
стоїть кома: це кортеж з одного елемента.

### 5.1. Що це

| Елемент | Що робить |
|---|---|
| `@admin.register(Book)` | реєструє модель в адмінці; те саме, що `admin.site.register(Book, BookAdmin)` |
| `ModelAdmin` | клас налаштувань, як модель показують в адмінці |
| `list_display` | колонки в списку записів (кортеж імен полів) |
| `search_fields` | рядок пошуку над списком; шукає за вказаними полями (`title`, `author`) |
| `list_filter` | панель фільтрів праворуч у списку; для дати — «Сьогодні», «Останні 7 днів» тощо |

- Кортеж з одного елемента пишуть з комою: `('published_date',)`, інакше
  це просто рядок у дужках.
- Як у 1С: `list_display` — колонки форми списку довідника,
  `search_fields` — пошук за рядком, `list_filter` — відбір у списку.

### 5.2. Адмінку довелося повернути

На скриншоті 19:59 у `INSTALLED_APPS` нема `django.contrib.admin` (розд. 3),
а викладач пише `admin.py`. Без цього застосунку `/admin/` не працює. У
нашій копії для перевірки повернуто:

- `"django.contrib.admin"` у `INSTALLED_APPS` (перед `auth`);
- `path("admin/", admin.site.urls)` і `from django.contrib import admin`
  у `core1/urls.py`;
- `makemigrations books` → `books/migrations/0001_initial.py`, `migrate`
  (додатково застосувались міграції `admin`).

Перевірка: `/admin/books/book/` відкривається, колонки — «Назва, Автор,
Ціна, Дата публікації, Дата створення» (підписи з `verbose_name`).
Викладач теж запустив адмінку (20:09–20:10), отже в нього `admin` підключений. Розд. 3: припущення «викладач прибрав адмінку навмисно» було помилковим.
Тестового користувача й книгу після перевірки видалено.

---

## 6. Серіалізатор BookSerializer (books/serializers.py)

Новий файл `books/serializers.py` (поруч із `models.py`). Стан на 20:18:

```python
from rest_framework import serializers
from .models import Book


class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ["id", "title", "author", "description", "price", "published_date", "created_at"]
        read_only_fields = ["id", "created_at"]
```

Рядок `fields` довший за 79 символів — так у викладача, перенесено як є.

### 6.1. Що це

- **Серіалізатор** перетворює об'єкт моделі (`Book`) на словник/JSON і
  назад, а при вхідних даних ще й **перевіряє** їх, як форма.
- `ModelSerializer` сам бере типи й обмеження з полів моделі
  (`max_length`, `blank`, `default`); вручну поля не оголошуємо.
- `class Meta`: `model` — з якої моделі, `fields` — які поля показувати.
- `id` у `fields` потрібен явно: його нема в моделі серед оголошених
  полів, але він є в JSON (клієнту потрібен ключ для `/books/5/`).
- Поле, якого нема в `fields`, у JSON не потрапить і з запиту не
  прийме (безпечний «білий список»).
- Як у 1С: структура обміну/XDTO-пакет зі списком реквізитів, яку 1С
  заповнює з довідника й записує назад з перевіркою типів.

### 6.2. read_only_fields

- `read_only_fields = ["id", "created_at"]` — ці поля **віддаються** у
  відповіді, але з запиту (`POST`, `PUT`, `PATCH`) **ігноруються**: клієнт
  не може задати свій `id` чи підробити дату створення.
- `id` Django ставить сам, `created_at` — через `auto_now_add=True`.
  Для `auto_now_add` DRF і так робить поле лише для читання; явний
  запис у списку робить намір видимим.
- Вимагається від клієнта (обов'язкові): `title`, `author`,
  `published_date`. Необов'язкові: `description` (`blank=True`) і
  `price` (є `default=0`).
- Приклад відповіді:

```json
{"id": 1, "title": "Кобзар", "author": "Т. Шевченко", "description": "",
 "price": "250.00", "published_date": "2026-11-10T18:00:00Z",
 "created_at": "2026-11-10T18:10:00Z"}
```

---

## 7. generics чи ViewSet — що це (питання на занятті)

В'юха DRF отримує запит, бере дані з бази, віддає їх через серіалізатор
і повертає `Response` із потрібним кодом. Писати це вручну для кожного
ресурсу довго, тому DRF дає **три рівні** готових в'юх — від ручного до
майже автоматичного.

| Рівень | Клас | Скільки коду |
|---|---|---|
| 1 | `APIView` | усе вручну: `get`, `post`, `Response`, коди |
| 2 | `generics.*` | вказуємо `queryset` і `serializer_class` — решту робить DRF |
| 3 | `ViewSet` / `ModelViewSet` | один клас = усі дії CRUD; адреси будує `router` |

### 7.1. generics — окрема в'юха на дію (або пару дій)

`rest_framework.generics` — це класи на основі міксинів (урок 13): кожен
уміє одну чи дві дії.

| Клас | Методи | Адреса | Дія |
|---|---|---|---|
| `ListAPIView` | GET | `/books/` | список |
| `CreateAPIView` | POST | `/books/` | створити |
| `ListCreateAPIView` | GET, POST | `/books/` | список + створити |
| `RetrieveAPIView` | GET | `/books/5/` | одна книга |
| `UpdateAPIView` | PUT, PATCH | `/books/5/` | змінити |
| `DestroyAPIView` | DELETE | `/books/5/` | видалити |
| `RetrieveUpdateDestroyAPIView` | GET, PUT, PATCH, DELETE | `/books/5/` | одна книга: читати, змінити, видалити |

```python
from rest_framework import generics
from .models import Book
from .serializers import BookSerializer


class BookListCreateView(generics.ListCreateAPIView):
    queryset = Book.objects.all()
    serializer_class = BookSerializer


class BookDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Book.objects.all()
    serializer_class = BookSerializer
```

Адреси прописуємо **вручну** в `urls.py`:

```python
from django.urls import path
from .views import BookListCreateView, BookDetailView

urlpatterns = [
    path("books/", BookListCreateView.as_view()),
    path("books/<int:pk>/", BookDetailView.as_view()),
]
```

Два класи: один для колекції (`/books/`), другий для одного запису
(`/books/<pk>/`). Параметр `pk` DRF сам підставляє у вибірку.

### 7.2. ViewSet — один клас на весь ресурс

`ModelViewSet` вміє **всі** дії CRUD:

| Дія (action) | Метод + адреса |
|---|---|
| `list` | GET `/books/` |
| `create` | POST `/books/` |
| `retrieve` | GET `/books/5/` |
| `update` | PUT `/books/5/` |
| `partial_update` | PATCH `/books/5/` |
| `destroy` | DELETE `/books/5/` |

```python
from rest_framework import viewsets


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all()
    serializer_class = BookSerializer
```

Адреси — через `router`, який сам зв'язує метод HTTP з дією:

```python
from rest_framework.routers import DefaultRouter
from .views import BookViewSet

router = DefaultRouter()
router.register("books", BookViewSet)

urlpatterns = router.urls
```

Це дає `/books/` і `/books/<pk>/` без `path(...)` на кожну в'юху.
`DefaultRouter` додатково будує кореневу сторінку API зі списком
ресурсів.

Тільки читання — `ReadOnlyModelViewSet` (лише `list` і `retrieve`).
Потрібна частина дій — `GenericViewSet` + потрібні міксини
(`mixins.ListModelMixin`, `mixins.CreateModelMixin` тощо).

### 7.3. Що обирати

| | generics | ViewSet |
|---|---|---|
| Класів на ресурс | 2 (список / деталь) | 1 |
| Адреси | вручну в `urls.py` | `router` |
| Гнучкість | кожна в'юха окремо, видно, що вона робить | усе в одному класі |
| Коли | потрібні лише деякі дії, нестандартні адреси | стандартний повний CRUD |

Обидва підходи дають **однакову** поведінку для клієнта: ті самі
адреси, методи і коди відповіді. Різниця лише в тому, скільки коду
пишемо і хто будує адреси.

### 7.4. Як у 1С

| DRF | 1С |
|---|---|
| `generics.*` | окремий обробник метода в шаблоні URL HTTP-сервісу під кожну дію |
| `ViewSet` | один HTTP-сервіс з повним набором шаблонів і методів для ресурсу |
| `router` | автоматичне створення шаблонів URL |
| `queryset` | запит, що вибирає елементи довідника |
| `serializer_class` | структура обміну для запису/читання |

### 7.5. Питання для самоперевірки

1. Чому `generics` потребують два класи, а `ViewSet` — один?
2. Що за що відповідає: `queryset`, `serializer_class`, `router`?
3. Яка дія виконується для PATCH `/books/5/` у `ViewSet`?
4. Коли краще `ListCreateAPIView`, а не `ModelViewSet`?
5. Що поверне `ReadOnlyModelViewSet` на POST?

---

## 8. Перша в'юха: BookListView (books/views.py)

Викладач іде шляхом **generics** (розд. 7.1). Стан на 20:23:

```python
from rest_framework import generics
from .models import Book
from .serializers import BookSerializer


class BookListView(generics.ListAPIView):
    queryset = Book.objects.all()
    serializer_class = BookSerializer
```

### 8.1. Що тут

- `ListAPIView` — лише **GET-список**: віддає всі книги масивом JSON.
  POST/PUT/DELETE цей клас не приймає (відповідь 405).
- `queryset = Book.objects.all()` — звідки брати записи. Це **атрибут
  класу**, DRF сам виконує запит при кожному зверненні й не кешує
  результат між запитами.
- `serializer_class = BookSerializer` — як перетворювати кожен запис
  на JSON (розд. 6).
- Тіла методів нема: `get()` уже написаний у `ListAPIView` (він же
  викликає `list()` з міксина `ListModelMixin`).
- Ім'я `BookListView` — не `BookListCreateView`: поки лише читання,
  створення викладач додасть пізніше.

`urls.py` у застосунку ще нема: в'юха поки **недосяжна** з браузера.
Наступний крок — підключити її в адресах.

## 9. Ще дві в'юхи: BookCreateView і BookDetailView

Стан `views.py` на 20:28 — три окремі в'юхи, кожна з docstring
українською:

```python
from rest_framework import generics
from .models import Book
from .serializers import BookSerializer


class BookListView(generics.ListAPIView):
    """Ендпоінт для отримання списку всіх книг (GET)"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer


class BookCreateView(generics.CreateAPIView):
    """Ендпоінт для створення нової книги (POST)"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer


class BookDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Ендпоінт для перегляду, оновлення та видалення конкретної книги за ID (GET, PUT, PATCH, DELETE)"""
```

У `BookDetailView` поки є лише docstring; `queryset` і
`serializer_class` викладач ще не дописав (див. наступні скриншоти).
Docstring довший за 79 символів — так у викладача.

### 9.1. Розподіл

| В'юха | Клас DRF | Методи | Адреса |
|---|---|---|---|
| `BookListView` | `ListAPIView` | GET | `/books/` |
| `BookCreateView` | `CreateAPIView` | POST | `/books/create/` (адреси викладач ще не писав) |
| `BookDetailView` | `RetrieveUpdateDestroyAPIView` | GET, PUT, PATCH, DELETE | `/books/<id>/` |

- Тут викладач розділив список і створення на **два** класи
  (`ListAPIView` + `CreateAPIView`), а в розд. 7.1 ми писали один
  `ListCreateAPIView`. Результат для клієнта той самий, але адреси для
  двох в'юх треба прописати різні (або повторити адресу, що менш
  зручно).
- `CreateAPIView` приймає **лише POST**: GET дає 405. Перед записом DRF
  перевіряє дані через серіалізатор; при помилці — 400, при успіху — 201
  і створений запис у тілі відповіді.
- `RetrieveUpdateDestroyAPIView` бере запис за `pk` з адреси. Без
  `queryset` і `serializer_class` клас не працює (помилка в `get_queryset`).
- Docstring першої в'юхи DRF показує на сторінці browsable API як опис
  ендпоінта — ще одна причина писати його змістовним.

## 10. Адреси: books/urls.py і core1/urls.py

Стан на 20:34 (сервер уже запущено на `127.0.0.1:8000`, у терміналі
Django 5.2.19).

**`books/urls.py`** — адреси застосунку (імпорти на скриншоті не видно,
дописано стандартні):

```python
from django.urls import path
from .views import BookListView, BookCreateView, BookDetailView

urlpatterns = [
    path('books/', BookListView.as_view(), name='book_list'),
    path('books/create/', BookCreateView.as_view(), name='book_create'),
    path('books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
```

**`core1/urls.py`** — корінь проєкту, застосунок підключено під `api/`:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('books.urls')),
]
```

PyCharm над кожним `path` показує повну адресу: `/api/books/`,
`/api/books/create/`, `/api/books/{pk}/`.

### 10.1. Навіщо два `urls.py`

- `core1/urls.py` — **кореневі** адреси проєкту: розподіляє запити за
  початком шляху.
- `books/urls.py` — адреси **самого застосунку**; корінь підключає їх
  через `include()`.
- Так застосунок не залежить від префікса: його можна підключити під
  `api/`, `v1/` чи будь-яким іншим.
- Як у 1С: кореневий файл — головний HTTP-сервіс з кореневим URL, а
  `books/urls.py` — набір шаблонів URL усередині нього.

### 10.2. Розбір рядків

| Рядок | Що означає |
|---|---|
| `include('books.urls')` | підключити список адрес із модуля `books/urls.py`; рядок, а не імпорт |
| `.as_view()` | перетворює клас-в'юху на функцію, яку може викликати Django (як у CBV, урок 13) |
| `<int:pk>` | частина адреси — ціле число; потрапляє у в'юху як `pk` |
| `name='book_list'` | ім'я адреси для `reverse('book_list')` |

Порядок важливий: `books/create/` стоїть **перед** `books/<int:pk>/`. Тут
конфлікту нема (`create` — не число), але зі `<str:...>` перший збіг
перехопив би запит.

### 10.3. Результат: що повертає API

Перевірено `APIClient` (чиста тестова база):

| Запит | Код | Пояснення |
|---|---|---|
| GET `/api/books/` | 200 `[]` | список; порожній, доки нема книг |
| POST `/api/books/create/` | 201 | створено; у відповіді книга з `id` |
| GET `/api/books/1/` | 200 | одна книга |
| PATCH `/api/books/1/` `{"price": "300.00"}` | 200 | змінено лише ціну |
| DELETE `/api/books/1/` | 204 | видалено, тіла нема |
| GET `/api/books/1/` після видалення | 404 | `No Book matches the given query.` |
| POST `/api/books/` | 405 | у `ListAPIView` нема POST |
| GET `/api/books/create/` | 405 | у `CreateAPIView` нема GET |

Це та сама поведінка, яку розбирали в розд. 1 і 9.

### 10.4. Окреме середовище для практики

У загальному `D:\PY\.venv` стоїть Django 6.1.1, а DRF 3.15.2 з ним
**несумісний**: `ImportError: cannot import name 'cc_delim_re' from
'django.utils.cache'` при `from rest_framework import generics`. У
викладача Django 5.2.19. Тому для уроку 26 створено окреме
середовище `Урок 26/практика/.venv` (Django 5.2.19 + DRF 3.18.3). Запуск:

```
cd "Урок 26/практика/core1"
..\.venv\Scripts\python manage.py runserver
```

У `books/apps.py` додано `default_auto_field = "django.db.models.BigAutoField"`
(у Django 5.2 його генерує `startapp`; без нього `check` дає
попередження W042).

### 10.5. Дописано у `BookDetailView`

На скриншоті 20:28 у `BookDetailView` був лише docstring. Для роботи
в'юха потребує `queryset` і `serializer_class`, тому дописано їх так
само, як у двох інших в'юх (з'ясуємо по наступних скриншотах, чи так у
викладача).

---

## 11. Демонстрація: browsable API (20:38)

Викладач відкриває в браузері `http://127.0.0.1:8000/api/books/`.
DRF показує **сторінку Book List** (browsable API), а не «голий» JSON:

```
GET /api/books/

HTTP 200 OK
Allow: GET, HEAD, OPTIONS
Content-Type: application/json
Vary: Accept

[
    {
        "id": 1,
        "title": "test book 1",
        "author": "test author 1",
        "description": "Some description",
        "price": "1000.00",
        "published_date": "2026-11-01T18:37:21Z",
        "created_at": "2026-11-10T18:37:33.332294Z"
    }
]
```

Книгу `test book 1` викладач перед цим додав через адмінку (вкладка
«Select book to change» поруч).

### 11.1. Що видно на сторінці

| Елемент | Звідки береться |
|---|---|
| заголовок «Book List» | назва класу `BookListView` → «Book List» |
| «Ендпоінт для отримання списку всіх книг (GET)» | docstring класу (розд. 9) |
| `Allow: GET, HEAD, OPTIONS` | `ListAPIView` дозволяє лише читання; POST/PUT/DELETE тут нема |
| кнопка `OPTIONS` | запит `OPTIONS` — опис ендпоінта (які методи й поля) |
| кнопка `GET` | оновити відповідь |
| `Content-Type: application/json` | відповідь — JSON; сторінка — лише обгортка для людини |
| «user» праворуч у шапці | поточний користувач сесії (увійшов через адмінку) |

### 11.2. Висновки

- `"price": "1000.00"` — **рядок**, а не число (розд. 4: `DecimalField`
  у DRF віддається рядком, щоб не втратити точність).
- Дати в ISO 8601 з `Z` — час за UTC; `created_at` має мікросекунди,
  бо ставиться автоматично (`auto_now_add`).
- Ключі `id` і `created_at` присутні, хоч у них `read_only` (розд. 6.2):
  клієнт їх лише читає.
- Та сама сторінка для клієнта з `Accept: application/json` (мобільний
  застосунок, `curl`) віддасть чистий JSON без HTML: це **content
  negotiation**, заголовок `Vary: Accept` про це.
- Як у 1С: це як відкрити в браузері URL HTTP-сервісу й побачити
  відповідь; DRF ще й малює форму для перегляду.

---

## 12. Одна книга: /api/books/<id>/ (питання на занятті)

Одну книгу віддає `BookDetailView` (`RetrieveUpdateDestroyAPIView`) за
адресою з `pk` — `books/<int:pk>/`:

```
GET /api/books/1/

HTTP 200 OK
Allow: GET, PUT, PATCH, DELETE, HEAD, OPTIONS

{
    "id": 1,
    "title": "test book 1",
    "author": "test author 1",
    "description": "Some description",
    "price": "1000.00",
    "published_date": "2026-11-01T18:37:21Z",
    "created_at": "2026-11-10T18:37:33.332294Z"
}
```

На відміну від списку, відповідь — **один об'єкт** (`{...}`), а не масив
(`[...]`).

### 12.1. Що відбувається

1. `<int:pk>` у `urls.py` вихоплює число з адреси: `1`.
2. `BookDetailView` бере `queryset = Book.objects.all()` і шукає в ньому
   запис з `pk=1` (`get_object()`).
3. Знайдено — серіалізує через `BookSerializer` → 200.
4. Не знайдено — `404` і `{"detail": "No Book matches the given query."}`.

### 12.2. Ця сама адреса — решта дій

| Метод | Що робить | Код |
|---|---|---|
| GET | прочитати | 200 |
| PUT | замінити всі поля (потрібні всі обов'язкові) | 200 |
| PATCH | змінити частину полів | 200 |
| DELETE | видалити | 204 |

На сторінці browsable API внизу з'являються форма й кнопки PUT, DELETE
(у списку їх не було: `ListAPIView` лише читає).

### 12.3. Типові помилки

- `/api/books/abc/` — не підходить під `<int:pk>`, тому 404 від самого
  Django (не від DRF).
- PUT без обов'язкового поля (`title`, `author`, `published_date`) —
  400 зі списком помилок; PATCH те саме поле не вимагає.
- Поле `id` у тілі PUT ігнорується: воно `read_only` (розд. 6.2).
- Як у 1С: це читання конкретного елемента довідника за посиланням чи
  кодом, а не всього списку.

---

## 13. Той самий CRUD через ViewSet: BookViewSet

Після демонстрації generics (розд. 8–12) викладач дописує в `views.py`
**третій спосіб** (розд. 7.2). Стан на 20:47:

```python
from rest_framework import generics, viewsets
from .models import Book
from .serializers import BookSerializer

# BookListView, BookCreateView, BookDetailView — як у розд. 8–9
# (на скриншоті згорнуті)


class BookViewSet(viewsets.ModelViewSet):
    """ViewSet, який автоматично надає операції: list, create, retrieve, update, partial_update, destroy"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer
```

Docstring на скриншоті 20:49 обрізаний краєм панелі після
`list, create, r...`; кінець (`retrieve, update, partial_update,
destroy`) відновлено за списком дій `ModelViewSet` (розд. 7.2). У
`import` додано `viewsets`.

У `books/urls.py` на 20:49 видно імпорти — збігаються з дописаними в
розд. 10: `from django.urls import path` і `from .views import
BookListView, BookCreateView, BookDetailView`. Курсор стоїть на
порожньому рядку 2 між ними — викладач збирається додати імпорт
(імовірно `from rest_framework.routers import DefaultRouter`).

### 13.1. Порівняння з generics

| | generics (розд. 9) | `BookViewSet` |
|---|---|---|
| Класів | 3 (`List`, `Create`, `Detail`) | 1 |
| Рядків | ~15 | 3 |
| Дії | ті самі шість: list, create, retrieve, update, partial_update, destroy | ті самі |
| Адреси | вручну в `books/urls.py` | поки **нема**: потрібен `router` (розд. 7.2) |

`ModelViewSet` — це `GenericViewSet` + п'ять міксинів
(`ListModelMixin`, `CreateModelMixin`, `RetrieveModelMixin`,
`UpdateModelMixin`, `DestroyModelMixin`), як `generics` у розд. 7, але
зібрані в один клас.

Сам по собі `BookViewSet` ще **недосяжний**: його не підключено в
`urls.py`. Наступний крок — `DefaultRouter` і `router.register(...)`.

### 13.2. Що було видно в терміналі (20:42–20:44)

Журнал сервера під час демонстрації:

```
GET    /api/books/    200      — список
GET    /api/books/1/  200      — одна книга
DELETE /api/books/1/  200      — видалення з браузера
GET    /api/books/    200      — список після видалення
```

- Видалення в браузері показує `200`, а не `204`: сторінка browsable
  API після видалення перемальовується, тому `204` підміняється на
  `200`. Клієнту без браузера (`curl`, `APIClient`) прийде справжній
  `204` (розд. 10.3).
- Після `DELETE` список знову запитано: книга зникла.
- `304 Not Modified` для `/static/rest_framework/...` — браузер бере
  стилі й скрипти з кешу.

---

## 14. Router: DefaultRouter у books/urls.py (20:51)

```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BookListView, BookCreateView, BookDetailView, BookViewSet

router = DefaultRouter()
router.register(r'books', BookViewSet, basename='book')

urlpatterns = [
    path('books/', BookListView.as_view(), name='book_list'),
    path('books/create/', BookCreateView.as_view(), name='book_create'),
    path('books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
    path('', include(router.urls))
]
```

Після останнього `path(...)` коми нема — так у викладача (синтаксично
допустимо, але стиль: кома в кінці кожного елемента).

### 14.1. Що робить router

| Рядок | Що означає |
|---|---|
| `DefaultRouter()` | об'єкт, який сам будує адреси для ViewSet |
| `register(r'books', BookViewSet, basename='book')` | префікс адреси `books`, клас, базове ім'я для `reverse` |
| `include(router.urls)` | підключити всі згенеровані адреси |

Згенеровані адреси (усередині `/api/`):

| Адреса | Ім'я | Дії ViewSet |
|---|---|---|
| `books/` | `book-list` | GET → `list`, POST → `create` |
| `books/<pk>/` | `book-detail` | GET → `retrieve`, PUT → `update`, PATCH → `partial_update`, DELETE → `destroy` |
| `` (корінь) | `api-root` | сторінка зі списком ресурсів: `{"books": ".../api/books/"}` |
| `books.json`, `books/<pk>.json` | — | ті самі дії з форматом у суфіксі |

- `r'books'` — raw-рядок; тут спецсимволів нема, `r` не обов'язковий
  (звичка з регулярних виразів).
- `basename='book'` дає імена `book-list`, `book-detail` (через дефіс).
  Імена generics-адрес — `book_list`, `book_detail` (через
  підкреслення): конфлікту імен нема.
- `DefaultRouter` на відміну від `SimpleRouter` додає кореневу сторінку
  `/api/` і `.json`-суфікси.

### 14.2. Увага: ViewSet перекритий generics-адресами

Django перебирає `urlpatterns` **згори вниз** і зупиняється на
**першому** збігу. Адреси `books/` і `books/<int:pk>/` стоять раніше за
`include(router.urls)`, тому запити на них іде в generics-в'юхи, а
`BookViewSet` для цих адрес **не викликається**.

Перевірено:

| Запит | Куди потрапив | Результат |
|---|---|---|
| GET `/api/` | корінь router | 200 `{"books": ".../api/books/"}` |
| GET `/api/books/` | `BookListView` | 200 |
| POST `/api/books/` | `BookListView` | **405** (у ViewSet був би 201) |
| GET `/api/books/1/` | `BookDetailView` | 200 |
| GET `/api/books.json` | `BookViewSet` | 200 — єдиний шлях, що доходить до ViewSet |

Тобто в такому вигляді два підходи підключені **одночасно на ті самі
адреси**, і працює лише перший. Для навчального порівняння це не
заважає (поведінка generics і ViewSet однакова), але в реальному
проєкті обирають **один** спосіб:

```python
# лише ViewSet
urlpatterns = [
    path('', include(router.urls)),
]
```

або дають ViewSet окремий префікс (`router.register(r'v2/books', ...)`),
щоб обидва варіанти були доступні.

### 14.3. Як у 1С

- `router.register` — як додати в HTTP-сервіс шаблон URL `/books/{id}`
  з методами GET/POST/PUT/DELETE одразу, а не по одному.
- Перекриття адрес — як два шаблони HTTP-сервісу з однаковим
  URL: спрацює той, що знайдено першим.

---

## 15. ViewSet під окремим префіксом test_view_set/ (20:54)

Викладач виправив перекриття з розд. 14.2: router переніс **на початок**
під власний префікс, а generics-список закоментував:

```python
urlpatterns = [
    path('test_view_set/', include(router.urls)),
    # path('books/', BookListView.as_view(), name='book_list'),
    path('books/create/', BookCreateView.as_view(), name='book_create'),
    path('books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
```

Рядки 1–6 (імпорти, `router`, `register`) — без змін (розд. 14). Старий
`path('', include(router.urls))` прибрано.

### 15.1. Як складається адреса

```
/api/            ← core1/urls.py:   path('api/', include('books.urls'))
  test_view_set/ ← books/urls.py:   path('test_view_set/', include(router.urls))
    books/       ← router.register(r'books', ...)
      2/         ← pk
= /api/test_view_set/books/2/
```

Префікси **склеюються зліва направо** від кореня до router.

### 15.2. Журнал сервера викладача

| Запит | Код | Чому |
|---|---|---|
| GET `/` | 404 | у корені проєкту адрес нема (лише `admin/` і `api/`) |
| GET `/api/books/1/` | 404 | книгу 1 видалено раніше (розд. 13.2) |
| GET `/api/books/2/` | 200 | книга 2 є, відповідає `BookDetailView` |
| GET `/test_view_set/api/books/2/` | 404 | **префікси переставлено**: `test_view_set/` написано перед `api/` |

Правильна адреса — `/api/test_view_set/books/2/`.

### 15.3. Перевірено в нашій копії

| Запит | Куди | Результат |
|---|---|---|
| POST `/api/test_view_set/books/` | `BookViewSet.create` | 201 — тепер ViewSet приймає POST |
| GET `/api/test_view_set/` | корінь router | 200 `{"books": ".../api/test_view_set/books/"}` |
| GET `/api/test_view_set/books/` | `BookViewSet.list` | 200 |
| GET `/api/test_view_set/books/1/` | `BookViewSet.retrieve` | 200 |
| GET `/api/books/1/` | `BookDetailView` | 200 |
| GET `/api/books/` | — | **404**: список generics закоментовано |
| GET `/test_view_set/api/books/1/` | — | 404 (як у викладача) |

- Тепер обидва підходи працюють **паралельно** на різних адресах: старі
  generics (`/api/books/create/`, `/api/books/<pk>/`) і новий ViewSet
  (`/api/test_view_set/books/...`).
- Наслідок закоментованого рядка: GET `/api/books/` більше не існує —
  список книг лише через ViewSet.
- PyCharm над закоментованим рядком досі показує підказку
  `/api/books/` — це лише підказка IDE, адреси вже нема.

### 15.4. Виправлено в нашій копії: список повернуто

Щоб обидва підходи працювали **повністю** і паралельно, рядок списку
розкоментовано (у викладача він закоментований):

```python
urlpatterns = [
    path('test_view_set/', include(router.urls)),
    path('books/', BookListView.as_view(), name='book_list'),
    path('books/create/', BookCreateView.as_view(), name='book_create'),
    path('books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
```

Конфлікту нема: router тепер під своїм префіксом `test_view_set/`, тому
`books/` і `test_view_set/books/` — різні адреси. Перевірено на сервері:

| Адреса | Код | Хто відповідає |
|---|---|---|
| `/api/books/` | 200 | `BookListView` (generics) |
| `/api/books/create/` (GET) | 405 | `BookCreateView` приймає лише POST — так і має бути |
| `/api/books/<pk>/` | 200 | `BookDetailView` (generics) |
| `/api/test_view_set/` | 200 | корінь router |
| `/api/test_view_set/books/` | 200 | `BookViewSet` |
| `/api/` | 404 | корінь router тепер не тут, а в `/api/test_view_set/` |

---

## 16. Що таке тротлінг (питання на занятті)

**Throttling** (тротлінг, «дроселювання») — обмеження **кількості
запитів** від одного клієнта за проміжок часу. Наприклад: анонім — не
більше 100 запитів на день, користувач — 1000. Перевищив — сервер
відповідає **429 Too Many Requests** і заголовком `Retry-After` (через
скільки секунд можна знову).

Навіщо:

- захист від надто активних клієнтів і скриптів-перебирачів;
- справедливий розподіл ресурсів між користувачами;
- тарифи API: безкоштовно — 100 запитів/год, платно — більше;
- захист від підбору пароля на ендпоінті входу.

### 16.1. Тротлінг і permissions

| | permissions (урок 16) | throttling |
|---|---|---|
| Питання | **чи можна** цьому клієнту? | **як часто** можна? |
| Відмова | 401 / 403 | 429 |
| Стан | ні, лише перевірка прав | так: лічильник запитів у кеші |

### 16.2. Як увімкнути в DRF

Глобально — у `settings.py`:

```python
REST_FRAMEWORK = {
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/day",
        "user": "1000/day",
    },
}
```

Для однієї в'юхи — атрибутом класу:

```python
from rest_framework.throttling import AnonRateThrottle


class BookCreateView(generics.CreateAPIView):
    queryset = Book.objects.all()
    serializer_class = BookSerializer
    throttle_classes = [AnonRateThrottle]
```

Частота: `"5/second"`, `"10/minute"`, `"100/hour"`, `"1000/day"`.

### 16.3. Класи

| Клас | Кого рахує | Ключ у налаштуваннях |
|---|---|---|
| `AnonRateThrottle` | анонімів за **IP** | `"anon"` |
| `UserRateThrottle` | користувачів за **id** (анонімів — за IP) | `"user"` |
| `ScopedRateThrottle` | окремий ліміт на групу ендпоінтів: у в'юсі `throttle_scope = "uploads"` | `"uploads"` |

Свій клас — наслідувати `SimpleRateThrottle` і перевизначити
`get_cache_key()` (наприклад, рахувати за API-ключем).

### 16.4. Пастки

- Лічильник живе в **кеші Django**. За замовчуванням це `LocMemCache` —
  пам'ять **одного процесу**. Якщо сервер запущено кількома воркерами
  (gunicorn, Docker-репліки), кожен рахує окремо, і ліміт фактично
  множиться. Для продакшну — спільний кеш, напр. **Redis** (урок 23).
- За проксі (nginx) усі запити приходять з IP проксі — усі аноніми
  ділять один ліміт. Потрібен `NUM_PROXIES` у `REST_FRAMEWORK`, щоб DRF
  брав IP із `X-Forwarded-For`.
- Тротлінг — **не захист від DDoS**: запит усе одно доходить до Django.
  Масові атаки ріжуть раніше — nginx (`limit_req`), Cloudflare.
- У тестах ліміти заважають: між тестами чистити кеш (`cache.clear()`)
  або вимикати тротлінг у тестових налаштуваннях.

### 16.5. Як у 1С

Вбудованого тротлінгу в HTTP-сервісах 1С нема. Аналог робиться вручну:
лічильник звернень (регістр відомостей або параметр сеансу/кеш на
сервері) за ключем «IP/користувач + період» і перевірка на початку
обробника: перевищено — `Ответ.КодСостояния = 429`. Схоже також на
обмеження кількості сеансів ліцензією — тільки там ліміт одночасних
підключень, а тут — частоти запитів.

### 16.6. Питання для самоперевірки

1. Чим 429 відрізняється від 403?
2. Чому з `LocMemCache` ліміт при 4 воркерах стає вчетверо більшим?
3. Як задати окремий ліміт лише для ендпоінта завантаження файлів?
4. Чому тротлінг DRF не рятує від DDoS?

---

## 17. Тротлінг у проєкті: REST_FRAMEWORK у settings.py (21:01)

Викладач додав у кінець `core1/settings.py` саме те, що розбирали в
розд. 16.2:

```python
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/day',
        'user': '1000/day',
    }
}
```

- `DEFAULT_AUTO_FIELD` у викладача є, бо `settings.py` створено Django
  5.2. У нашому (створеному Django 6.1) його не було — дописано так само
  (ми раніше компенсували це в `books/apps.py`, розд. 10.4).
- Тротлінг тепер діє на **всі** в'юхи DRF: і generics, і `BookViewSet`.
  На адмінку (`/admin/`) — ні: це не DRF.
- Аноніма рахують за IP (100 запитів на добу), залогіненого — за `id`
  (1000).

### 17.1. Перевірка

Щоб не робити 100 запитів, у тестовому прогоні ліміт `anon` тимчасово
знижено до `3/minute` (у `settings.py` лишилось `100/day`):

| Запит | Код | `Retry-After` |
|---|---|---|
| 1 | 200 | — |
| 2 | 200 | — |
| 3 | 200 | — |
| 4 | **429** | 60 |
| 5 | **429** | 60 |

Тіло відповіді 429:
`{"detail": "Request was throttled. Expected available in 60 seconds."}`

### 17.2. Нюанси

- Лічильник — у кеші за замовчуванням (`LocMemCache`), тобто в пам'яті
  процесу `runserver`. Перезапуск сервера **обнуляє** ліміти.
- Запити з browsable API в браузері теж рахуються (і завантаження
  сторінки, і натискання кнопок).
- У журналі викладача о 20:55 видно `GET /api/ 200` — корінь router
  знову на `/api/`; отже, `urls.py` у нього змінився після 20:54
  (скриншоту зі зміною не було).

---

## 18. Тротлінг для окремої в'юхи — початок (21:03)

У `books/views.py` викладач додає імпорт (PyCharm підказує
`AnonRateThrottle`):

```python
from rest_framework import generics, viewsets
from rest_framework.throttling import AnonRateThrottle
from .models import Book
from .serializers import BookSerializer
```

Далі, імовірно, `throttle_classes = [AnonRateThrottle]` в одній із
в'юх (розд. 16.2) — дописуємо за наступним скриншотом. Поки імпорт не
використано (PyCharm підсвічує його сірим).

Над `BookViewSet` PyCharm показує адресу `/api/books` і «2 usages» —
отже, у `urls.py` викладача router знову зареєстровано без префікса
`test_view_set/` (див. 17.2). Точний вміст `urls.py` на скриншотах не
показано.

### 18.1. Наш варіант urls.py (вміст викладача не показано)

За підказкою PyCharm (`/api/books` над `BookViewSet`) і журналом
(`GET /api/ 200`) router у викладача знову підключено в корінь `api/`.
Щоб generics не перекривали ViewSet (розд. 14.2) і не зникли, у нашій
копії їх винесено під окремий префікс `generics/`:

```python
urlpatterns = [
    path('', include(router.urls)),
    path('generics/books/', BookListView.as_view(), name='book_list'),
    path('generics/books/create/', BookCreateView.as_view(), name='book_create'),
    path('generics/books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
```

| Адреса | Хто відповідає |
|---|---|
| `/api/` | корінь router (`APIRootView`) |
| `/api/books/`, `/api/books/<pk>/` | `BookViewSet` — увесь CRUD |
| `/api/generics/books/` | `BookListView` |
| `/api/generics/books/create/` | `BookCreateView` |
| `/api/generics/books/<pk>/` | `BookDetailView` |

Перевірено: POST `/api/books/` → 201 (ViewSet), PATCH → 200, DELETE → 204;
generics під `/api/generics/...` → 200/201; книга, видалена через ViewSet,
у generics дає 404 — **база одна**, різні лише в'юхи.

Тепер порядок рядків не важливий: префікси різні, збігів нема.

---

## 19. Практика: модель Product і весь CRUD

**Завдання викладача:** створити модель «Продукт» з 5–6 полями і зробити
для неї все, що робили з `Book`.

Зроблено окремим застосунком `products` у тому самому проєкті `core1`
(`python manage.py startapp products`, `"products"` в `INSTALLED_APPS`).

### 19.1. Модель — 6 полів

```python
class Product(models.Model):
    """Товар."""
    name = models.CharField(max_length=150, verbose_name="Назва")
    description = models.TextField(blank=True, verbose_name="Опис")
    price = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Ціна"
    )
    quantity = models.PositiveIntegerField(
        default=0, verbose_name="Кількість"
    )
    is_available = models.BooleanField(
        default=True, verbose_name="В наявності"
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата створення"
    )

    def __str__(self) -> str:
        """Назва."""
        return self.name
```

Нові типи полів порівняно з `Book`:

- `PositiveIntegerField` — ціле число **≥ 0**; від'ємну кількість база й
  серіалізатор не приймуть (400).
- `BooleanField(default=True)` — так/ні; без `default` у формі DRF було
  б `False`.
- У `price` нема `default` → поле **обов'язкове** (на відміну від
  `Book.price`).
- `__str__` дописано (у `Book` викладач його так і не закінчив).

### 19.2. Що повторено з уроку

| Шар | Файл | Що в ньому |
|---|---|---|
| Адмінка | `admin.py` | `@admin.register`, `list_display`, `search_fields`, `list_filter` |
| Серіалізатор | `serializers.py` | `ModelSerializer`, `fields`, `read_only_fields = ["id", "created_at"]` |
| generics | `views.py` | `ProductListView`, `ProductCreateView`, `ProductDetailView` |
| ViewSet | `views.py` | `ProductViewSet(viewsets.ModelViewSet)` |
| Адреси | `urls.py` | `DefaultRouter` + generics під `generics/` |
| Тротлінг | `views.py` | `throttle_classes = [AnonRateThrottle]` на створенні |
| Корінь | `core1/urls.py` | `path('api/shop/', include('products.urls'))` |

### 19.3. Адреси

| Адреса | Хто |
|---|---|
| `/api/shop/` | корінь router |
| `/api/shop/products/`, `/api/shop/products/<pk>/` | `ProductViewSet` |
| `/api/shop/generics/products/` | `ProductListView` |
| `/api/shop/generics/products/create/` | `ProductCreateView` |
| `/api/shop/generics/products/<pk>/` | `ProductDetailView` |

Чому префікс `api/shop/`, а не `api/`: у `books` уже є `DefaultRouter`
у корені `api/`. Другий router у тому самому корені дав би **другу**
сторінку `api-root` на ту саму адресу — спрацювала б лише перша
(розд. 14.2), і `products` у ній не було б.

### 19.4. Тести (`products/tests.py`) — 12, усі зелені

| Клас | Що перевіряє |
|---|---|
| `ProductViewSetTests` | список, створення (201), 400 без ціни, один товар, PATCH, `id` не змінюється, DELETE → 204, потім 404 |
| `ProductGenericsTests` | список лише GET (POST → 405), створення лише POST (GET → 405), PUT, 404 |
| `ProductThrottleTests` | третій POST при ліміті `2/minute` → 429 і `Retry-After` |

```
..\.venv\Scripts\python manage.py test products
Ran 12 tests ... OK
```

Тротлінг у тесті:

- ліміт підмінено `patch.object(AnonRateThrottle, "THROTTLE_RATES",
  {"anon": "2/minute"})` — як `patch` в уроці 24; `override_settings`
  тут **не працює**: `THROTTLE_RATES` читається з налаштувань один раз
  при імпорті DRF;
- у `setUp` — `cache.clear()`: лічильник у кеші живе між тестами, і без
  очищення один тест «з'їдав» би ліміт іншого.

### 19.5. Як у 1С

- `Product` — довідник «Номенклатура» з реквізитами Найменування,
  Опис, Ціна (Число 10,2), Кількість (Число, неотрицательное), ВНаявності
  (Булево), ДатаСтворення.
- `PositiveIntegerField` — як «Неотрицательное» в типі Число.

### 19.6. У браузері: `/api/shop/products/`

Сторінка «Product List» — 3 товари, `Allow: GET, POST, HEAD, OPTIONS`
(ViewSet приймає і POST), опис «Усі операції.» — docstring
`ProductViewSet`. Знизу — HTML-форма з підписами з `verbose_name`
(Назва, Опис, Ціна, Кількість, В наявності).

Що помітили:

- Хлібні крихти «Api Root / Api Root / Product List» — **два** корені
  router: `/api/` (books) і `/api/shop/` (products). Це наслідок двох
  `DefaultRouter`; для одного проєкту краще один router на всі
  застосунки.
- Прапорець «В наявності» у HTML-формі **не відмічений**, хоча
  `default=True`. HTML-форма не відправляє невідмічений чекбокс, і DRF
  розуміє це як `False`. Через «Raw data» (JSON) без поля
  `is_available` спрацює `default=True` (тест `test_create`).

---

## 20. Що таке DefaultRouter (питання на занятті)

**Router** — об'єкт DRF, який **сам будує адреси** (`urlpatterns`) для
ViewSet. ViewSet знає дії (`list`, `create`, `retrieve`…), але не знає
адрес; router зв'язує «метод HTTP + адреса» з дією.

Без router довелося б писати так:

```python
book_list = BookViewSet.as_view({"get": "list", "post": "create"})
book_detail = BookViewSet.as_view({
    "get": "retrieve",
    "put": "update",
    "patch": "partial_update",
    "delete": "destroy",
})

urlpatterns = [
    path("books/", book_list, name="book-list"),
    path("books/<int:pk>/", book_detail, name="book-detail"),
]
```

З router — два рядки:

```python
router = DefaultRouter()
router.register(r"books", BookViewSet, basename="book")
```

### 20.1. Що саме згенеровано (`router.urls` у нашому `core1`)

```
^books/$                                          book-list
^books\.(?P<format>[a-z0-9]+)/?$                  book-list
^books/(?P<pk>[^/.]+)/$                           book-detail
^books/(?P<pk>[^/.]+)\.(?P<format>[a-z0-9]+)/?$   book-detail
                                                  api-root
<drf_format_suffix:format>                        api-root
```

| Адреса | Ім'я | Дії |
|---|---|---|
| `books/` | `book-list` | GET → `list`, POST → `create` |
| `books/<pk>/` | `book-detail` | GET → `retrieve`, PUT → `update`, PATCH → `partial_update`, DELETE → `destroy` |
| `books.json`, `books/<pk>.json` | ті самі | те саме, формат у суфіксі |
| `` (корінь) | `api-root` | сторінка зі списком ресурсів |

Адреси — регулярні вирази (`^...$`), а не `path`-конвертери: тому `pk`
тут `[^/.]+` (будь-що без `/` і `.`), а не лише число, як у
`<int:pk>`.

### 20.2. DefaultRouter і SimpleRouter

| | `SimpleRouter` | `DefaultRouter` |
|---|---|---|
| `list` / `detail` адреси | так | так |
| коренева сторінка `api-root` | **ні** | так: `{"books": ".../api/books/"}` |
| суфікси формату `.json`, `.api` | ні | так |

`DefaultRouter` = `SimpleRouter` + корінь + суфікси. Для browsable API
зручніший `DefaultRouter`; коли корінь не потрібен або router кілька
(як у нас `books` і `products`, розд. 19.6) — `SimpleRouter`.

### 20.3. Параметри `register`

| Параметр | Що означає |
|---|---|
| `prefix` (`r"books"`) | початок адреси |
| `viewset` | клас ViewSet |
| `basename` (`"book"`) | основа імен: `book-list`, `book-detail` |

`basename` можна не вказувати, якщо у ViewSet є атрибут `queryset`:
DRF візьме ім'я моделі в нижньому регістрі (`Book` → `book`). Обов'язковим
він стає, коли замість `queryset` перевизначено `get_queryset()`.

### 20.4. Додаткові дії: `@action`

Router бачить і власні методи ViewSet з декоратором `@action`:

```python
from rest_framework.decorators import action
from rest_framework.response import Response


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all()
    serializer_class = BookSerializer

    @action(detail=False)
    def cheap(self, request):
        books = self.get_queryset().filter(price__lt=200)
        return Response(self.get_serializer(books, many=True).data)
```

| `detail` | Адреса | Ім'я |
|---|---|---|
| `False` | `books/cheap/` | `book-cheap` |
| `True` | `books/<pk>/cheap/` | `book-cheap` |

### 20.5. Пастки

- Router — **лише для ViewSet**. `generics`-в'юхи (`BookListView`)
  через `register` не підключити — тільки `path(...)`.
- Імена через **дефіс** (`book-list`), у наших generics — через
  підкреслення (`book_list`). У `reverse()` писати саме ту форму.
- `trailing_slash=False` (`DefaultRouter(trailing_slash=False)`) —
  адреси без кінцевого `/`: `books`, `books/5`.
- Два `DefaultRouter` в одному корені дають два `api-root` на одну
  адресу — працює лише перший (розд. 14.2, 19.6).

### 20.6. Як у 1С

Router — як конструктор HTTP-сервісу, що сам створює шаблони URL
`/books` і `/books/{id}` і прив'язує до них методи GET/POST/PUT/DELETE.
`api-root` — схожий на опис сервісу зі списком доступних шаблонів.

### 20.7. Питання для самоперевірки

1. Що зробить `DefaultRouter`, чого не робить `SimpleRouter`?
2. Яке ім'я матиме адреса списку при `basename="book"`?
3. Коли `basename` обов'язковий?
4. Чому `BookListView` не можна передати в `router.register`?

---
