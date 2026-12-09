# Урок 28 — DRF: авторизація та безпека (JWT)

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 27 — DRF: пагінація, APIView, фільтри, `@action`

### 0.1. Що було

```
APIView            свої методи get/post, Response без серіалізатора (LibraryStatsAPIView, /api/stats/)
вкладений серіал.  ReviewSerializer(many=True, read_only=True) у BookDetailSerializer
пагінація          DEFAULT_PAGINATION_CLASS + PAGE_SIZE → {count, next, previous, results}
django-filter      DjangoFilterBackend, filterset_fields (кортеж / словник), свій FilterSet
@action            detail=True → /books/<pk>/discount/, detail=False → /books/statistics_by_category/
Category           ForeignKey(SET_NULL, related_name='books'), category_name (write_only) на запис
REST_FRAMEWORK     одне місце налаштувань API: тротлінг, пагінація, фільтр-бекенди
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| `APIView` | немає `queryset` і пагінації — усе вручну |
| Пагінація | список став «конвертом» → старі тести на `len(response.data)` падають |
| Фільтри | `filterset_fields`, не `filter_fields`; невідомий параметр ігнорується мовчки |
| `related_name` | без нього вкладений серіалізатор і `Count("books")` не знайдуть зв'язок |
| Гроші | `Decimal`, не `float`: `Decimal * float` → `TypeError` |
| `@action` | `methods=["post"]`, ім'я адреси `book-discount` |

### 0.3. Питання для самоперевірки

1. Чому `/api/stats/` (`APIView`) не пагінується, а `/api/books/` — так?
2. Що перемагає: `filterset_fields` чи `filterset_class`?
3. Які адреси створить router для `@action(detail=True)` і `detail=False`?
4. Хто зараз може викликати `POST /api/books/<pk>/discount/`?
   (Відповідь: **будь-хто**, навіть анонім — ось тема сьогоднішнього уроку.)

### 0.4. Місток до уроку 28 — «хто ти?» і «що тобі можна?»

Наш API з уроків 26–27 відкритий усім: анонім може змінити ціну,
видалити книгу, дати знижку 99 %. Сьогодні закриваємо:

| Питання | Термін | DRF |
|---|---|---|
| **Хто** робить запит? | автентифікація (authentication) | `DEFAULT_AUTHENTICATION_CLASSES`: Session, Basic, Token, **JWT** |
| **Що** йому можна? | авторизація (authorization), права | `permission_classes`: `AllowAny`, `IsAuthenticated`, `IsAdminUser`, `IsAuthenticatedOrReadOnly`, свій `BasePermission` |
| Як часто? | тротлінг | `anon` / `user` — тепер `user` нарешті має сенс |

Чому не сесії, як у звичайному Django (урок 16)? Сесія = cookie +
запис на сервері, зручно для браузера. API ж викликають мобільний
застосунок, інший сервер, 1С — cookie там незручні, а CSRF заважає.
Тому клієнт отримує **токен** і надсилає його в кожному запиті:

```
Authorization: Bearer <access-токен>
```

**JWT** (JSON Web Token) — три частини через крапку, кожна base64url:

```
eyJhbGciOiJIUzI1NiJ9 . eyJ1c2VyX2lkIjo1LCJleHAiOjE3...} . SflKxwRJSMeKKF2QT4fwpM...
      header                      payload                         signature
 {"alg": "HS256"}      {"user_id": 5, "exp": ...}       HMAC(header.payload, SECRET_KEY)
```

- payload **не зашифрований**, лише закодований — паролі й секрети туди не класти;
- підпис робиться `SECRET_KEY` — підробити токен без ключа не можна;
- сервер **нічого не зберігає**: перевірив підпис і `exp` → знає, хто це.

Пара токенів у `djangorestframework-simplejwt`:

| Токен | Живе | Для чого |
|---|---|---|
| `access` | хвилини (за замовч. 5 хв) | ходити в API |
| `refresh` | дні (за замовч. 1 день) | отримати новий `access`, не вводячи пароль |

Типові адреси:

```
POST /api/token/          {"username", "password"}  → {"access", "refresh"}
POST /api/token/refresh/  {"refresh"}               → {"access"}
POST /api/token/verify/   {"token"}                 → 200 або 401
```

| Що вже знаємо | Де знадобиться сьогодні |
|---|---|
| `CustomUser`, `login_required`, CSRF (урок 16) | `IsAuthenticated` — «`login_required` для API» |
| OAuth 2.0 (урок 16, розд. 5) | теж токени, але видає чужий сервер (Google) |
| simplejwt, `RefreshToken.for_user`, `credentials(HTTP_AUTHORIZATION="Bearer ...")` (урок 24, розд. 4.15–4.19) | тести захищених ендпоінтів |
| `REST_FRAMEWORK` у `settings.py` (уроки 26–27) | туди ж `DEFAULT_AUTHENTICATION_CLASSES`, `DEFAULT_PERMISSION_CLASSES` |
| `@action` (урок 27) | `@action(..., permission_classes=[IsAdminUser])` — права на окрему дію |

Коди відповідей, які сьогодні побачимо:

| Код | Коли |
|---|---|
| `401 Unauthorized` | «не знаю, хто ти»: немає токена, токен прострочений або підроблений |
| `403 Forbidden` | «знаю, хто ти, але не можна»: звичайний користувач видаляє книгу |

### 0.5. Як у 1С

| Python / DRF | 1С |
|---|---|
| автентифікація | вхід користувача ІБ: пароль, ОС-автентифікація, OpenID |
| `permission_classes` | ролі і права (`ПравоДоступа("Изменение", ...)`), RLS |
| `IsAdminUser` | роль «ПолныеПрава» |
| Basic у HTTP-сервісі 1С | `BasicAuthentication` — логін/пароль у кожному запиті |
| JWT | маркер доступу: перевірили один раз — далі ходиш з «перепусткою» до `exp` |
| `401` / `403` | «Неверный логин или пароль» / «Нарушение прав доступа» |

### 0.6. Питання на занятті: що таке пагінація

**Пагінація** — віддавати довгий список **сторінками** (порціями), а не
весь одразу. Як у Google: 10 результатів на сторінку і «Далі».

Навіщо: у базі 100 000 книжок. Без пагінації `GET /api/books/` дістане
всі з БД, перетворить на JSON на кілька мегабайт і відправить клієнту —
повільно для сервера, мережі й телефону, який це показує. Людині ж
потрібні перші 20.

У нашому `core1` (урок 27, розд. 6) увімкнено для всього API:

```python
REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 5,
}
```

Що змінилося у відповіді — список загорнувся в «конверт»:

```
GET /api/books/          → без пагінації:  [ {...}, {...}, ... усі 10 ]

GET /api/books/?page=2   → з пагінацією:
{
    "count": 10,                                        ← скільки всього
    "next": null,                                       ← адреса наступної сторінки
    "previous": "http://127.0.0.1:8027/api/books/",     ← попередньої
    "results": [ {...}, ... книги 6–10 ]                ← сама порція
}
```

Під капотом до запиту додаються `LIMIT 5 OFFSET 5` — база віддає лише
потрібні рядки.

| Клас DRF | Параметри в адресі | Коли |
|---|---|---|
| `PageNumberPagination` | `?page=2` | звичайні сторінки 1, 2, 3 |
| `LimitOffsetPagination` | `?limit=20&offset=40` | «дай 20, пропусти 40» |
| `CursorPagination` | `?cursor=cD0yMDI2...` | стрічки, нескінченний скрол; стабільна при додаванні записів |

Пастки:
- список має бути **впорядкований** (`order_by`), інакше записи можуть
  перескакувати між сторінками → `UnorderedObjectListWarning`;
- старі тести `len(response.data) == 10` ламаються: тепер дані в
  `response.data["results"]`.

Як у 1С: динамічний список у формі не читає весь довідник — підтягує
порції по мірі прокрутки; у запиті це `ВЫБРАТЬ ПЕРВЫЕ 5`.

### 0.7. Питання на занятті: як кастомізувати ендпоінт

Від «підкрутити готовий» до «написати свій» — чотири рівні.

**1. Налаштувати атрибутами** (код не пишемо):

```python
class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.order_by("id")
    serializer_class = BookSerializer
    filterset_class = BookFilter                 # фільтри
    pagination_class = None                      # вимкнути пагінацію тут
    permission_classes = [IsAuthenticated]       # права (сьогодні)
    http_method_names = ["get", "post"]          # заборонити PUT/PATCH/DELETE
```

**2. Перевизначити хук** — змінити шматок поведінки стандартної дії:

```python
    def get_queryset(self):
        """Що показувати."""
        return Book.objects.filter(owner=self.request.user)

    def get_serializer_class(self):
        """Різні серіалізатори для списку і деталей."""
        if self.action == "retrieve":
            return BookDetailSerializer
        return BookSerializer

    def perform_create(self, serializer):
        """Що дописати при створенні."""
        serializer.save(owner=self.request.user)
```

| Хук | Коли спрацьовує |
|---|---|
| `get_queryset()` | `list`, `retrieve`, `update`, `destroy` — які записи взагалі доступні |
| `get_serializer_class()` | будь-яка дія — який серіалізатор узяти |
| `get_permissions()` | будь-яка дія — права залежно від `self.action` |
| `perform_create/update/destroy()` | збереження/видалення — дописати поля, лог, лист |

**3. Перевизначити дію повністю** — свій код замість стандартного:

```python
    def destroy(self, request, *args, **kwargs):
        """Не видаляти, а ховати."""
        book = self.get_object()
        book.is_active = False
        book.save()
        return Response(status=status.HTTP_204_NO_CONTENT)
```

**4. Новий ендпоінт:**
- `@action` у ViewSet — додаткова адреса поруч із CRUD (урок 27):
  ```python
  @action(detail=True, methods=["post"], url_path="set-discount",
          permission_classes=[IsAdminUser])
  def discount(self, request, pk=None):
      ...
  ```
  `url_path` — своя адреса (`/books/5/set-discount/`), `permission_classes` —
  свої права лише для цієї дії;
- `APIView` — окрема адреса без моделі (`/api/stats/`, урок 27, розд. 1).

Правило: бери найнижчий рівень, якого вистачає. Хук на 3 рядки краще,
ніж переписаний `create` на 30 — менше шансів зламати валідацію і коди
відповідей.

Як у 1С: атрибути — властивості об'єкта в конфігураторі; хуки — обробники
подій (`ПередЗаписью`, `ПриЗаписи`); перевизначена дія — своя команда
замість стандартної; `@action` — додатковий шаблон URL у HTTP-сервісі.

### 0.8. Питання на занятті: які можливості фільтрації

Три готові бекенди DRF + ручна фільтрація.

```python
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter, SearchFilter


class BookViewSet(viewsets.ModelViewSet):
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = BookFilter
    search_fields = ["title", "author", "category__name"]
    ordering_fields = ["price", "published_date"]
    ordering = ["id"]
```

Увага: `filter_backends` у класі **замінює** `DEFAULT_FILTER_BACKENDS`
із settings, а не доповнює — перелічуємо всі потрібні.

| Що | Адреса | Як налаштувати |
|---|---|---|
| точна рівність | `?category=2&author=Шевченко` | `filterset_fields = ["category", "author"]` |
| умови (lookup) | `?price__gte=100&price__lte=300` | `filterset_fields = {"price": ["gte", "lte"], "title": ["icontains"]}` |
| свої імена, діапазон | `?min_price=100&max_price=300` | свій `FilterSet` з `NumberFilter(field_name="price", lookup_expr="gte")` |
| свій метод | `?has_discount=true` | `BooleanFilter(method="filter_has_discount")` |
| за зв'язаною моделлю | `?category__name=Поезія` | подвійне підкреслення через `ForeignKey` |
| пошук по кількох полях | `?search=кобз` | `SearchFilter` + `search_fields` |
| сортування | `?ordering=-price` | `OrderingFilter` + `ordering_fields` |

Lookup-и, які найчастіше потрібні: `exact`, `iexact`, `icontains`,
`startswith`, `gt/gte/lt/lte`, `in` (`?id__in=1,2,3` — через `BaseInFilter`),
`isnull`, `range`, `year` для дат (`published_date__year`).

Префікси в `search_fields`: `^title` — починається з, `=title` — точно,
без префікса — `icontains`.

**Ручна фільтрація** — коли умова залежить не від параметрів, а від того,
**хто питає** (сьогоднішня тема):

```python
    def get_queryset(self):
        """Лише свої книги."""
        return Book.objects.filter(owner=self.request.user)
```

Це вже не фільтр «для зручності», а захист: клієнт не може його
вимкнути, прибравши параметр з адреси.

Пастки (урок 27): невідомий параметр ігнорується мовчки; `icontains` для
кирилиці в SQLite чутливий до регістру; `filterset_class` перемагає
`filterset_fields`.

Як у 1С: `?category=2` — відбір динамічного списку; `SearchFilter` —
рядок пошуку у формі списку; `?ordering=-price` — клік по колонці;
`get_queryset` по користувачу — RLS.

#### Рядок `from django_filters.rest_framework import DjangoFilterBackend`

```
django_filters        — пакет django-filter (pip install django-filter)
  .rest_framework     — його частина для DRF
    DjangoFilterBackend — клас-«фільтр-бекенд»
```

Сам імпорт нічого не робить — лише робить клас доступним у
`books/views.py`. Працювати він починає тут (рядки 36–38):

```python
filter_backends = (DjangoFilterBackend,)
filterset_class = BookFilter
```

Що робить `DjangoFilterBackend` на кожен `GET /api/books/?...`:
1. бере `queryset` в'юхи (`Book.objects...`);
2. дивиться `filterset_class` / `filterset_fields` — які параметри дозволені;
3. читає їх з `request.query_params` (`?min_price=100`);
4. додає до queryset `.filter(price__gte=100)` → SQL `WHERE price >= 100`;
5. повертає звужений queryset далі — пагінації й серіалізатору.

Без `filterset_class`/`filterset_fields` бекенд підключений, але нічого
не фільтрує — параметри ігноруються мовчки.

У нашому `core1` він підключений **двічі**: у `settings.py`
(`DEFAULT_FILTER_BACKENDS`, для всіх в'юх) і в `BookViewSet`
(`filter_backends`). Для `BookViewSet` рядок у класі зайвий — працює й
без нього; а якщо пізніше додати `SearchFilter`, у класі треба
перелічити всі бекенди (розд. 0.8).

### 0.9. Питання на занятті: що таке `ModelViewSet`

`ModelViewSet` — готовий клас DRF, який **одним класом** дає повний CRUD
для моделі. Достатньо двох рядків:

```python
class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all()
    serializer_class = BookSerializer
```

Router (`router.register("books", BookViewSet)`) сам будує адреси:

| Метод і адреса | Дія (`self.action`) | Що робить |
|---|---|---|
| `GET /api/books/` | `list` | список (з пагінацією, фільтрами) |
| `POST /api/books/` | `create` | створити |
| `GET /api/books/5/` | `retrieve` | одна книга |
| `PUT /api/books/5/` | `update` | замінити всі поля |
| `PATCH /api/books/5/` | `partial_update` | змінити частину полів |
| `DELETE /api/books/5/` | `destroy` | видалити |

З чого складається (урок 26):

```
ModelViewSet = GenericViewSet
             + ListModelMixin      → list
             + CreateModelMixin    → create
             + RetrieveModelMixin  → retrieve
             + UpdateModelMixin    → update, partial_update
             + DestroyModelMixin   → destroy
```

Якщо всі шість не потрібні — `ReadOnlyModelViewSet` (лише `list` +
`retrieve`) або `GenericViewSet` + потрібні міксини.

Порівняння з тим, що вже бачили:

| | Класів | Адрес у `urls.py` |
|---|---|---|
| `generics.ListCreateAPIView` + `RetrieveUpdateDestroyAPIView` | 2 | 2 `path()` вручну |
| `ModelViewSet` | 1 | 0 — router |
| `APIView` | 1 | 1 `path()`, кожен метод пишемо самі |

Небезпека, з якої почнеться сьогоднішній урок: `ModelViewSet` без
`permission_classes` дозволяє **всім** — і `DELETE` теж.

Як у 1С: `ModelViewSet` — довідник, для якого платформа сама дає форму
списку, форму елемента, команди «Создать», «Записать», «Пометить на
удаление»; router — автоматично згенеровані команди й навігаційні
посилання.

---

## 1. Автентифікація і авторизація

### 1.1. Два різні питання

| | Автентифікація (authentication) | Авторизація (authorization) |
|---|---|---|
| Питання | **хто** ти? | **що** тобі можна? |
| Перевіряє | логін/пароль, токен, cookie сесії | права, ролі, власника запису |
| Результат | `request.user` (або `AnonymousUser`) | пустити далі або відмовити |
| Помилка | `401 Unauthorized` | `403 Forbidden` |
| У DRF | `authentication_classes` | `permission_classes` |

Метафора — офіс: охоронець на вході дивиться перепустку і впізнає тебе
(автентифікація); замок на дверях бухгалтерії вирішує, чи тобі туди
можна (авторизація). Впізнати можна без права зайти, а навпаки — ні:
авторизація завжди **після** автентифікації.

Пастка в назвах: HTTP-заголовок називається `Authorization`, а код
`401` — `Unauthorized`, хоча обидва насправді про **автентифікацію**.
Історична плутанина в стандарті.

### 1.2. Що DRF робить з кожним запитом

```
запит
  │
  ├─ 1. автентифікація  — по черзі пробує класи з DEFAULT_AUTHENTICATION_CLASSES;
  │                        перший, що впізнав → request.user, request.auth
  │                        жоден не впізнав → request.user = AnonymousUser (це НЕ помилка)
  │                        токен є, але зіпсований/прострочений → 401 одразу
  │
  ├─ 2. права           — усі класи з permission_classes; хоч один False →
  │                        анонім: 401, впізнаний: 403
  │
  ├─ 3. тротлінг        — anon / user ліміти → 429
  │
  └─ 4. метод в'юхи     — list, create, discount...
       └─ get_object()  → ще раз права на конкретний об'єкт (has_object_permission)
```

Це відбувається в `APIView.initial()` — тому працює і в `APIView`, і в
generics, і у ViewSet.

### 1.3. Способи автентифікації

| Клас | Що надсилає клієнт | Де зберігається | Коли |
|---|---|---|---|
| `SessionAuthentication` | cookie `sessionid` + CSRF | сервер (таблиця сесій) | браузер, browsable API, адмінка |
| `BasicAuthentication` | `Authorization: Basic base64(логін:пароль)` у **кожному** запиті | ніде | тести, внутрішні скрипти; лише HTTPS |
| `TokenAuthentication` | `Authorization: Token 9944b0...` | сервер (таблиця `authtoken`) | простий API, вічний токен |
| `JWTAuthentication` (simplejwt) | `Authorization: Bearer eyJ...` | **ніде** — перевіряється підпис | мобільні, SPA, мікросервіси |

```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",  # для browsable API
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
}
```

Без налаштувань DRF бере `Session` + `Basic` і права `AllowAny` —
тому наш API досі відкритий усім.

### 1.4. Права (permissions)

| Клас | Пускає |
|---|---|
| `AllowAny` | усіх (за замовчуванням) |
| `IsAuthenticated` | лише впізнаних |
| `IsAdminUser` | `user.is_staff == True` |
| `IsAuthenticatedOrReadOnly` | читати (`GET`, `HEAD`, `OPTIONS`) — усім, змінювати — впізнаним |
| `DjangoModelPermissions` | за правами Django з адмінки (`books.add_book`, `books.change_book`…) |

Де задати:

```python
class BookViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedOrReadOnly]        # на весь ViewSet

    @action(detail=True, methods=["post"],
            permission_classes=[IsAdminUser])                # на одну дію
    def discount(self, request, pk=None):
        ...

    def get_permissions(self):
        """Видаляти — лише адмін."""
        if self.action == "destroy":
            return [IsAdminUser()]
        return super().get_permissions()
```

Свій клас прав — два методи:

```python
from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsOwnerOrReadOnly(BasePermission):
    """Власник або читання."""

    def has_permission(self, request, view):
        """На весь запит."""
        return request.method in SAFE_METHODS or request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        """На конкретний запис."""
        if request.method in SAFE_METHODS:
            return True
        return obj.owner == request.user
```

`has_permission` — до роботи з базою («чи можна взагалі сюди»);
`has_object_permission` — коли вже знайдено запис, викликається з
`get_object()` («чи можна саме цю книгу»). Для `list` об'єктних прав
немає — там обмежуємо через `get_queryset()` (розд. 0.8).

### 1.5. Пастки

- **403 замість 401.** Якщо перший клас автентифікації —
  `SessionAuthentication`, анонім отримає `403`, бо в сесії немає
  заголовка `WWW-Authenticate`. Перший у списку — `JWTAuthentication` →
  правильний `401`.
- **Відсутній токен ≠ помилка.** Без заголовка `Authorization` користувач
  просто анонім; відмовлять лише права. Зіпсований токен → `401` навіть
  на `AllowAny`-ендпоінті.
- **`permission_classes` у класі замінює** `DEFAULT_PERMISSION_CLASSES`, а
  не доповнює (як і `filter_backends`).
- **Права перевіряються І**: `[IsAuthenticated, IsAdminUser]` — обидва
  мають бути `True`. Для «АБО» — `IsAdminUser | IsOwner` (оператор `|`).
- **Ховати ≠ захищати.** Прибрати кнопку з фронтенду — не захист; захист
  лише на сервері, у правах.

### 1.6. Як у 1С

| DRF | 1С |
|---|---|
| автентифікація | вхід у ІБ: пароль 1С, ОС, OpenID; `ИмяПользователя()` |
| `request.user` | `ПараметрыСеанса.ТекущийПользователь` |
| `AnonymousUser` | публікація HTTP-сервісу без автентифікації (від імені одного користувача з `default.vrd`) |
| `permission_classes` | ролі: `РольДоступна("ПолныеПрава")`, `ПравоДоступа(...)` |
| `IsAdminUser` | роль «ПолныеПрава» / «Администратор» |
| `has_object_permission`, `get_queryset` по користувачу | RLS — обмеження на рівні записів |
| `401` / `403` | «Ошибка аутентификации» / «Нарушение прав доступа» |

### 1.7. Де використовують JWT

| Де | Чому JWT, а не сесія |
|---|---|
| мобільний застосунок | немає зручних cookie; токен лежить у сховищі застосунку |
| SPA (React, Vue) на іншому домені | cookie між доменами + CSRF — біль; заголовок `Bearer` — просто |
| мікросервіси, сервер ↔ сервер | кожен сервіс сам перевіряє підпис, не питаючи сервер входу |
| кілька серверів за балансувальником | немає спільної таблиці сесій — нічого синхронізувати |
| OAuth / OpenID Connect («Увійти через Google») | `id_token` — це JWT |
| інтеграції (1С, скрипти) | отримали токен раз — далі без пароля в кожному запиті |

Де **не** треба: звичайний сайт на шаблонах Django в браузері — сесія
простіша і її можна відкликати миттєво.

Мінус JWT: виданий `access` не відкликати до `exp` (сервер нічого не
пам'ятає). Тому `access` короткий, а для `refresh` у simplejwt є
чорний список (`token_blacklist`) — вихід із системи.

### 1.8. OAuth 2.0 і JWT — що з чим

Детально OAuth 2.0 розібрано в **уроці 16, розд. 5** (ролі, Authorization
Code Flow, PKCE, `django-allauth`). Тут — як він стикується з JWT.

| | OAuth 2.0 | JWT |
|---|---|---|
| Що це | **протокол** (порядок дій): як застосунку отримати доступ до чужих даних **без пароля користувача** | **формат** токена: `header.payload.signature` |
| Відповідає на | «як видати токен і кому» | «як токен виглядає і як його перевірити» |
| Учасники | 4 ролі: власник даних, клієнт, сервер авторизації (Google), сервер ресурсів (API) | лише той, хто підписав, і той, хто перевіряє |
| Токен | будь-який рядок: може бути JWT, може бути випадковий | завжди JWT |

Вони не конкурують: OAuth — **процедура видачі перепустки**, JWT — **один
із видів перепустки**. Google за OAuth видає `id_token` у форматі JWT
(OpenID Connect — надбудова над OAuth для входу).

Сьогоднішній simplejwt — **не OAuth**: користувач дає пароль **нашому ж**
серверу, а той видає свій JWT. Третьої сторони немає.

| Задача | Що брати |
|---|---|
| вхід у наш API з нашого мобільного/фронтенду | simplejwt (JWT, сьогодні) |
| «Увійти через Google/GitHub» | OAuth 2.0 / OIDC, `django-allauth` |
| дати **чужим** застосункам доступ до наших даних («Дозволити застосунку X читати ваші книги?») | ми — сервер авторизації OAuth, `django-oauth-toolkit` |
| наш сервер до чужого API без користувача | OAuth Client Credentials |

Як у 1С: OAuth — як «Вход через OpenID» між базами (одна база ручається
за користувача іншій); JWT — як підписаний маркер, який іде в заголовку
запиту до HTTP-сервісу.

### 1.9. SAML (вимовляють «семл») — вхід для компаній

**SAML 2.0** (Security Assertion Markup Language, 2005) — старший
«родич» OAuth/OIDC для **корпоративного єдиного входу (SSO)**: працівник
один раз входить у систему компанії — і без пароля потрапляє в Jira,
Salesforce, Zoom, Google Workspace, 1С.

| Роль SAML | Хто | Аналог в OIDC |
|---|---|---|
| **IdP** (Identity Provider) | хто знає працівників: Active Directory / ADFS, Azure AD (Entra ID), Okta, Keycloak | сервер авторизації (Google) |
| **SP** (Service Provider) | сервіс, куди входять: Jira, наш Django-сайт | клієнт |
| **Assertion** | підписаний **XML**-документ «це Іван, відділ продажів, ролі: ...» | `id_token` (JWT) |

Як іде вхід (SP-initiated):

```
1. Працівник відкриває jira.company.com
2. Jira (SP): «я тебе не знаю» → редирект у браузері на IdP (AuthnRequest)
3. IdP: працівник уже увійшов у Windows/портал → пароль не питає
4. IdP → браузер → POST на jira.company.com/saml/acs: Assertion (XML, підпис сертифікатом IdP)
5. Jira перевіряє підпис публічним сертифікатом IdP → створює сесію
```

| | SAML 2.0 | OAuth 2.0 / OIDC | JWT (simplejwt) |
|---|---|---|---|
| Що це | протокол SSO | протокол доступу / входу | формат токена |
| Формат | XML + XML-підпис | JSON, токени (часто JWT) | JSON, base64url |
| Для чого | вхід працівників у корпоративні вебсервіси | «Увійти через Google», доступ застосунків до API | вхід у свій API |
| Мобільні, SPA, API | погано (важкий XML, редиректи браузера) | добре | добре |
| Де живе | великі компанії, держсектор, освіта | усюди | наш DRF |

У Django: `djangosaml2` (на `pysaml2`) або `python3-saml` (OneLogin);
сьогодні нові інтеграції частіше роблять на **OIDC**, SAML — коли
компанія-замовник має лише його (ADFS, старий IdP).

Як у 1С: «Вход через OpenID» і автентифікація ОС (домен Windows) — та
сама ідея SSO; SAML у 1С з коробки немає, зазвичай ставлять проміжний
IdP (Keycloak), який говорить і SAML, і OIDC.

### 1.10. Що ще буває — карта способів входу

**Хто надсилає «хто я» в кожному запиті:**

| Спосіб | Як | Де | У Django/DRF |
|---|---|---|---|
| Сесія + cookie | `sessionid`, дані на сервері | звичайні сайти | вбудовано |
| Basic | `Authorization: Basic base64(логін:пароль)` | тести, внутрішні скрипти, HTTP-сервіси 1С | `BasicAuthentication` |
| Digest | хеш пароля замість пароля | старі пристрої, роутери | — (застарів) |
| API-ключ | `X-Api-Key: ...` або `?api_key=` | публічні API (погода, карти), сервер ↔ сервер | `djangorestframework-api-key` |
| Token (DRF) | `Authorization: Token ...`, рядок у БД | прості API | `TokenAuthentication` |
| Knox | як Token, але кілька токенів, термін, хеш у БД | коли треба «вийти на всіх пристроях» | `django-rest-knox` |
| **JWT** | `Bearer eyJ...`, підпис, нічого в БД | мобільні, SPA, мікросервіси | `simplejwt` (сьогодні) |
| PASETO | «JWT без пасток»: без вибору алгоритму в заголовку | нові системи | `pyseto` |
| HMAC-підпис запиту | підписується **весь запит** секретом | AWS (SigV4), вебхуки Stripe/GitHub | пам'ятаємо з уроку 21: `Stripe-Signature` |
| mTLS | клієнтський **сертифікат** у TLS | банки, сервер ↔ сервер, держсистеми | на рівні nginx |

**Хто вирішує «це справді він» (протоколи і провайдери):**

| Що | Суть | Де |
|---|---|---|
| OAuth 2.0 | доступ застосунку без пароля користувача | «Дозволити застосунку…» (розд. 1.8) |
| OpenID Connect | вхід поверх OAuth, `id_token` = JWT | «Увійти через Google/Apple» |
| SAML 2.0 | SSO на XML | корпорації (розд. 1.9) |
| Kerberos / NTLM | вхід у домен Windows без повторного пароля | інтранет, 1С з автентифікацією ОС |
| LDAP / Active Directory | каталог працівників, перевірка пароля в ньому | `django-auth-ldap` |
| RADIUS | вхід у мережу: Wi-Fi, VPN | мережеве обладнання |

**Додатковий захист поверх пароля:**

| Що | Як |
|---|---|
| 2FA / MFA | друге підтвердження: код з SMS, застосунок (TOTP — Google Authenticator), push |
| TOTP | код з 6 цифр, міняється кожні 30 с (`django-otp`, `pyotp`) |
| Passkeys / WebAuthn / FIDO2 | вхід без пароля: відбиток пальця, Face ID, USB-ключ; секрет не покидає пристрій |
| Magic link | посилання на пошту «натисніть, щоб увійти» |
| OTP на пошту / SMS | одноразовий код замість пароля |

Як обрати для API: свій фронтенд/мобільний → **JWT**; інший сервер
компанії → **API-ключ** або JWT; партнер «підписує» події →
**HMAC**; «увійти через…» → **OIDC**; корпоративний клієнт → **SAML**
або OIDC; гроші/держсистеми → **mTLS**. Людям — пароль + **2FA** або
**passkeys**.

### 1.11. OpenID Connect (OIDC) — «хто це» поверх OAuth

**Проблема OAuth 2.0:** він про **доступ** («дозволь читати календар»),
а не про **особу**. `access_token` — ключ до API, але з нього клієнт
офіційно не дізнається, хто користувач. Кожен провайдер робив вхід
по-своєму → OIDC (2014) стандартизував.

**OIDC = OAuth 2.0 + три речі:**

| Що додає | Суть |
|---|---|
| `scope=openid` | «мені потрібна особа, а не лише доступ» (+ `email`, `profile`) |
| **`id_token`** | **JWT** від провайдера: хто, ким виданий, для кого, до коли |
| `/userinfo` | адреса, де за `access_token` можна взяти ім'я, email, фото |

І для зручності — **discovery**: усі адреси провайдера лежать за
`https://accounts.google.com/.well-known/openid-configuration`
(де вхід, де токен, де ключі `jwks_uri`).

Вміст `id_token` (payload, «claims»):

```json
{
    "iss": "https://accounts.google.com",
    "sub": "110169484474386276334",
    "aud": "наш_client_id",
    "exp": 1795000000,
    "iat": 1794996400,
    "nonce": "x7Fq2...",
    "email": "ivan@example.com",
    "email_verified": true,
    "name": "Іван Петренко"
}
```

| Claim | Що це | Що перевірити |
|---|---|---|
| `iss` | хто видав | збігається з провайдером |
| `sub` | **постійний id користувача** у провайдера | саме його зберігаємо як зв'язок, не email |
| `aud` | для кого виданий | = наш `client_id` (інакше токен для чужого сайту) |
| `exp` / `iat` | до коли / коли видано | не прострочений |
| `nonce` | випадковий рядок з нашого запиту | той самий — захист від повтору |
| підпис | RS256, публічні ключі з `jwks_uri` | валідний |

Порівняно з нашим simplejwt: там підпис **HS256** — один `SECRET_KEY`,
яким і підписуємо, і перевіряємо. В OIDC — **RS256**: Google підписує
приватним ключем, а перевіряє будь-хто публічним (з `jwks_uri`).

Потік (Authorization Code + PKCE, як в уроці 16, розд. 5.3) — той самий,
що в OAuth, лише в `scope` є `openid`, а у відповіді від `/token`
приходять **`id_token`** + `access_token` (+ `refresh_token`).

| | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Питання | що застосунку **можна** | **хто** користувач |
| Головний токен | `access_token` (для API) | `id_token` (для клієнта) |
| Формат | будь-який | `id_token` — завжди JWT |
| Приклад | «Дозволити застосунку читати Google Drive» | «Увійти через Google» |

Провайдери OIDC: Google, Apple, Microsoft (Entra ID), GitLab, Okta,
Auth0, **Keycloak** (свій, безкоштовний — часто ставлять у компаніях,
говорить і OIDC, і SAML).

У Django: `django-allauth` (провайдери Google, Apple…, або загальний
`openid_connect`), `mozilla-django-oidc`. Свій API за OIDC: фронтенд
отримує токен від Keycloak, а DRF перевіряє його підпис ключами з
`jwks_uri` (simplejwt вміє: `ALGORITHM="RS256"`, `JWK_URL`).

Пастки:
- **`access_token` для входу не використовувати** — він може бути для
  іншого клієнта; особу брати з перевіреного `id_token`;
- зв'язувати акаунт за `sub` (+ `iss`), а не за email — email змінюють;
- `email` без `email_verified: true` не довіряти.

Як у 1С: «Вход через OpenID» з 8.3 — власний механізм 1С; новіші версії
платформи вміють і OpenID Connect (налаштування в `default.vrd`,
провайдери Google, Keycloak тощо) — «Увійти через Google» в веб-клієнті.

---

## 2. Практика

`core1` з уроку 27 скопійовано в `Урок 28\практика\core1` (база з
книгами, категоріями, відгуками). venv — той самий, уроку 26.

### 2.1. Встановлення simplejwt (викладач, 20:23)

У викладача в терміналі PyCharm:

```
(.venv) PS C:\Users\User\PycharmProjects\core1> pip istall djangorestframework-simplejwt
ERROR: unknown command "istall" - maybe you meant "install"
```

Одрук `istall` — pip підказав правильну команду. Правильно:

```
pip install djangorestframework-simplejwt
```

У нас (venv уроку 26):

```
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" -m pip install djangorestframework-simplejwt
```

Встановилося:

| Пакет | Версія | Навіщо |
|---|---|---|
| `djangorestframework_simplejwt` | 5.5.1 | видача і перевірка JWT для DRF |
| `PyJWT` | 2.15.1 | залежність: кодування/декодування і підпис JWT |

Поруч стоять Django 5.2.19, DRF 3.18.3, django-filter 26.2.

Нюанси:
- ім'я пакета для pip — `djangorestframework-simplejwt`, а в коді
  імпортуємо `rest_framework_simplejwt` (як `django-filter` →
  `django_filters`, урок 27, розд. 5.1);
- версія не закріплена — для проєкту краще записати в `requirements.txt`
  (`djangorestframework-simplejwt==5.5.1`);
- `pip install` у `(.venv)` ставить у venv проєкту; без активованого venv
  пакет піде в глобальний Python. Тому ми викликаємо `python.exe` venv
  явно: `-m pip` гарантує, що pip саме цього інтерпретатора.

У викладача pip поставив ті самі версії: `Successfully installed
djangorestframework-simplejwt-5.5.1 pyjwt-2.15.1`.

### 2.2. `rest_framework_simplejwt` в `INSTALLED_APPS` (`core1/settings.py`)

```python
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "books",
    "products",                     # у нас є, у викладача — ні
    "rest_framework",
    "django_filters",
    "rest_framework_simplejwt",     # нове
]
```

`manage.py check` — без помилок.

Що дає цей рядок: Django бачить пакет як застосунок — підтягуються його
**переклади** повідомлень («Token is invalid or expired» українською
при `LANGUAGE_CODE = "uk"`). Моделей і міграцій у самого
`rest_framework_simplejwt` немає.

Важливо: сам рядок у `INSTALLED_APPS` **ще нічого не захищає**. JWT
запрацює лише після двох кроків:
1. `DEFAULT_AUTHENTICATION_CLASSES` з `JWTAuthentication` у `REST_FRAMEWORK`;
2. адреси `TokenObtainPairView` / `TokenRefreshView` в `urls.py`.

А щоб анонім не міг змінювати дані, ще й `permission_classes`.

Не плутати з `"rest_framework_simplejwt.token_blacklist"` — окремий
застосунок **з міграціями** (таблиці виданих і відкликаних refresh-токенів),
потрібен для виходу з системи.

### 2.3. Викладач відкрив `REST_FRAMEWORK` (рядки 129–143)

Поки без змін — збігається з нашим (урок 27, розд. 6): тротлінг
`anon 5/minute`, `user 10/minute`, `PageNumberPagination`, `PAGE_SIZE 5`,
`DjangoFilterBackend`. Аутентифікації і прав ще немає — DRF бере
стандартні `SessionAuthentication` + `BasicAuthentication` і `AllowAny`.

Очікуємо, що сюди додасться (розд. 1.3):

```python
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
```

### 2.4. JWT і права в `REST_FRAMEWORK`, `SIMPLE_JWT` (викладач, 20:34)

```python
from datetime import timedelta          # на скриншоті не видно — без нього NameError

REST_FRAMEWORK = {
    # ... тротлінг, пагінація, фільтри — як було ...
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ),
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=5),
}
```

#### Що тут

| Рядок | Що робить |
|---|---|
| `DEFAULT_AUTHENTICATION_CLASSES` | **хто ти**: лише за заголовком `Authorization: Bearer <access>`. Сесія і Basic більше не працюють |
| `DEFAULT_PERMISSION_CLASSES` | **що можна**: `GET` — усім, `POST/PUT/PATCH/DELETE` — лише з токеном |
| `SIMPLE_JWT` | налаштування simplejwt; `ACCESS_TOKEN_LIFETIME` — скільки живе access |

Кортеж `( ..., )` замість списку `[ ... ]` — DRF приймає обидва; кома
після єдиного елемента обов'язкова, інакше це рядок у дужках, а не кортеж.

`timedelta(minutes=5)` — це і так значення за замовчуванням simplejwt;
інші типові: `REFRESH_TOKEN_LIFETIME = timedelta(days=1)`,
`AUTH_HEADER_TYPES = ("Bearer",)`, `ALGORITHM = "HS256"`,
`SIGNING_KEY = SECRET_KEY`.

#### Перевірка: старі тести впали — захист працює

Після змін у нашій копії `manage.py test books products`:

```
Ran 29 tests — FAILED (failures=19, errors=2)
AssertionError: 401 != 201     (test_create, test_create_with_category_name…)
AssertionError: 401 != 200     (test_update_price, test_partial_update…)
AssertionError: 401 != 204     (test_delete)
```

Усі `POST/PUT/PATCH/DELETE` без токена → **401**, а `GET` — проходять.
Тести писались для відкритого API; тепер їм треба автентифікуватися
(`self.client.force_authenticate(user)` або токен через
`credentials(HTTP_AUTHORIZATION="Bearer ...")`, як в уроці 24, розд. 4.19).

Цікаві випадки:
- `test_list_get_only`: чекали **405** (метод не дозволений), отримали
  **401**. DRF спершу виконує `initial()` — автентифікацію, права,
  тротлінг — і лише потім шукає метод. Аноніма не пускають навіть
  дізнатися, що метод заборонений.
- `test_anon_limit`: чекали **429**, отримали **401** — права
  перевіряються **раніше** за тротлінг (розд. 1.2).
- Відповідь 401, а не 403, бо перший (і єдиний) клас —
  `JWTAuthentication`, він дає заголовок `WWW-Authenticate: Bearer`
  (розд. 1.5).

#### Пастки

- **Browsable API**: без `SessionAuthentication` кнопка «Log in» не
  допоможе — браузер не надсилає `Bearer`. Змінювати дані тепер лише
  через Postman / curl / тести з токеном. Якщо потрібен і браузер —
  додати `'rest_framework.authentication.SessionAuthentication'` другим.
- `IsAuthenticatedOrReadOnly` у settings — **за замовчуванням**; у
  `LibraryStatsAPIView`, `BookViewSet` своїх `permission_classes` немає,
  тож діє він. Свій `permission_classes` у класі замінить його.
- Адрес для отримання токена ще немає — токен поки ніде взяти (наступний
  крок: `TokenObtainPairView` в `urls.py`).

### 2.5. Адреси для токенів: `core1/urls.py` (викладач, 20:38)

```python
from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import (
    TokenObtainPairView, TokenRefreshView
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('books.urls')),
    path('api/shop/', include('products.urls')),        # лише в нас
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]
```

#### Що тут

| Адреса | В'юха | Надсилаємо | Отримуємо |
|---|---|---|---|
| `POST /api/token/` | `TokenObtainPairView` | `{"username", "password"}` | `{"refresh", "access"}` |
| `POST /api/token/refresh/` | `TokenRefreshView` | `{"refresh"}` | `{"access"}` |

- це готові `APIView` з simplejwt — пишемо лише `path()`;
- «Pair» — бо видає **пару** токенів;
- на них стоїть `AllowAny` і своя `authentication_classes = ()` — інакше
  отримати токен без токена було б неможливо;
- адреси в **головному** `urls.py`, а не в `books/urls.py`: токен — для
  всього API, не лише для книжок.

Як отримати токен з консолі (PowerShell, `curl.exe`):

```
curl.exe -X POST http://127.0.0.1:8028/api/token/ -H "Content-Type: application/json" -d '{\"username\": \"admin\", \"password\": \"...\"}'
curl.exe -X PATCH http://127.0.0.1:8028/api/books/1/ -H "Authorization: Bearer <access>" -H "Content-Type: application/json" -d '{\"price\": \"250.00\"}'
```

#### Перевірка (наші тести, `books/tests.py` → `JwtTests`, 7 тестів OK)

| Тест | Що | Результат |
|---|---|---|
| `test_obtain_pair` | логін/пароль → `/api/token/` | 200, ключі `access`, `refresh`; у токені 2 крапки (3 частини) |
| `test_wrong_password` | невірний пароль | **401** |
| `test_read_without_token` | `GET /api/books/` без токена | 200 (`ReadOnly`) |
| `test_write_without_token` | `PATCH` без токена | **401**, заголовок `WWW-Authenticate: Bearer realm="api"` |
| `test_write_with_token` | `PATCH` з `Bearer <access>` | 200 |
| `test_broken_token` | у кінець токена дописано `x` (підпис зіпсовано) | **401** навіть на `GET` |
| `test_refresh` | `refresh` → `/api/token/refresh/` | 200, новий `access` |

`test_broken_token` — пастка з розд. 1.5 на практиці: **немає** токена →
анонім, читати можна; **зіпсований** токен → 401 одразу, навіть там,
де читати можна всім.

Старі 21 тест (`DiscountTests`, `CategoryTests`, `products`) досі
падають з 401 — їм треба додати автентифікацію (розд. 2.4).

### 2.6. Власник книги і `IsOwnerOrReadOnly` (викладач 20:41–20:45 + наше)

Що встиг показати викладач:
- `books/models.py`: імпорт `from django.contrib.auth.models import User`
  (і переписував рядок `category = models.ForeignKey(Category, on_delete=…)` —
  у нас `category` вже є з уроку 27, не чіпали);
- новий файл `books/permissions.py`, почато:

```python
from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
```

Решту скриншотів не було — **дописано нами** (позначено «наше»).

#### Модель (`books/models.py`, наше) + міграція `0006_book_owner`

```python
from django.contrib.auth.models import User


class Book(models.Model):
    # ...
    owner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='books',
        null=True,
        blank=True,
        verbose_name="Власник"
    )
```

- `SET_NULL` + `null=True` — бо 10 книг у базі вже є і власника в них
  немає; і щоб видалення користувача не видаляло книжки (`CASCADE` видалив би);
- `related_name='books'` → `user.books.all()` — книжки користувача.
- Краще писати `settings.AUTH_USER_MODEL` замість `User` — тоді код не
  зламається зі своєю моделлю користувача (урок 16, `CustomUser`). Тут —
  як у викладача, `User`.

#### Права (`books/permissions.py`)

```python
from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Читати можуть усі, змінювати — лише власник (або адмін)."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner == request.user or request.user.is_staff
```

- `SAFE_METHODS` = `('GET', 'HEAD', 'OPTIONS')` — читання;
- `or request.user.is_staff` — **наше**: книги без власника (старі) інакше
  не міг би змінити ніхто через API;
- `has_object_permission` викликається з `get_object()` — тобто для
  `retrieve`, `update`, `partial_update`, `destroy` **і наших `@action`
  `discount`, `update_price`** (вони теж викликають `self.get_object()`).
  Для `list` і `create` об'єкта немає — цей метод не викликається.

#### Серіалізатори (`books/serializers.py`, наше)

```python
    owner = serializers.ReadOnlyField(source='owner.username')
```

Додано в `BookSerializer` і `BookDetailSerializer` (+ `"owner"` у `fields`).
`ReadOnlyField` — клієнт бачить ім'я власника, але **не може** його
надіслати: `{"owner": "stranger"}` у `POST` мовчки ігнорується.

#### В'юха (`books/views.py`, наше)

```python
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from .permissions import IsOwnerOrReadOnly


class BookViewSet(viewsets.ModelViewSet):
    # ...
    permission_classes = [IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
```

- два класи — обидва мають пропустити (І): спершу «увійшов?», потім «твоя?»;
- `IsAuthenticatedOrReadOnly` тут повторюємо: `permission_classes` у класі
  **замінює** `DEFAULT_PERMISSION_CLASSES`. Без нього анонім пройшов би до
  `create` (у `IsOwnerOrReadOnly` немає `has_permission` → за
  замовчуванням `True`), а `perform_create` впав би на `owner=AnonymousUser`;
- `perform_create` — хук (розд. 0.7): власник береться **з токена**, а не
  з тіла запиту.

Адмінка: `owner` додано в `list_display`.

#### Перевірка — 38 тестів OK

Нові в `JwtTests`:

| Тест | Що | Результат |
|---|---|---|
| `test_write_with_token` | власник `reader` змінює свою книгу | 200 |
| `test_write_not_owner` | `stranger` з валідним токеном змінює чужу | **403** |
| `test_create_sets_owner` | `POST` з `"owner": "stranger"` від `reader` | 201, `owner = "reader"` |

401 → «не знаю, хто ти», 403 → «знаю, але книга не твоя» — обидва коди
на практиці.

Старі тести полагоджено:
- `DiscountTests`, `CategoryTests`: у `setUp` — користувач `owner`,
  `Book.objects.update(owner=...)`, `self.client.force_authenticate(user)`
  (DRF пропускає автентифікацію в тестах — токен не потрібен);
- `products`: `force_authenticate`; `test_list` — під пагінацію
  (`response.data["count"]`, `["results"]`, впав ще на уроці 27);
  `test_anon_limit` — тепер `GET` на список: анонімний `POST` отримує 401
  раніше за тротлінг, і 429 не дочекатися.

#### У базі

Користувачів у `db.sqlite3` немає, у 10 книг `owner = NULL`. Щоб
спробувати вручну:

```
cd "D:\PY\Урок 28\практика\core1"
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py createsuperuser
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py runserver 8028
```

Суперкористувач (`is_staff`) може змінювати й старі книги; нові книги
отримують власника автоматично.

### 2.7. `BookViewSet` у викладача (20:48–20:50)

```python
class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all()
    serializer_class = BookSerializer
    filter_backends = (DjangoFilterBackend,)
    filterset_class = BookFilter
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
    permission_classes = (IsOwnerOrReadOnly, )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
```

`perform_create` — як у нас (розд. 2.6). Різниця — у `permission_classes`.

#### Пастка: анонім доходить до `create` → 500

`permission_classes` у класі **замінює** `IsAuthenticatedOrReadOnly` із
settings. У `IsOwnerOrReadOnly` немає `has_permission`, а
`BasePermission.has_permission` за замовчуванням повертає `True`.
`has_object_permission` для `create` не викликається (об'єкта ще немає).
Отже анонімний `POST /api/books/` проходить усі перевірки і падає в
`perform_create`:

```
ValueError: Cannot assign "<AnonymousUser>": "Book.owner" must be a "User" instance.
```

Перевірено тимчасовим тестом з `patch.object(BookViewSet,
"permission_classes", (IsOwnerOrReadOnly,))` → клієнт отримав би
**500** замість **401**.

Виправлення (у нас):

```python
    permission_classes = [IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]
```

або додати в сам `IsOwnerOrReadOnly`:

```python
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or request.user.is_authenticated
```

Також лишились помилки з уроку 27: `Book.objects.all()` без `order_by`
(попередження пагінації), `if not discount_percent` (знижка 0 → 400),
`float(...)` (`Decimal * float` → 500) — у нас виправлені.

### 2.8. Викладач почав `@action update` (20:50) — конфлікт імен

```python
    @action(detail=True, methods=['patch'])
    def update(self, request, pk=None):
        book = self.get_object()
```

PyCharm уже показує адресу `/api/books/{pk}/update/` — але сервер з цим
кодом **не запуститься**. Перевірено (router з таким ViewSet):

```
django.core.exceptions.ImproperlyConfigured:
Cannot use the @action decorator on the following methods, as they are existing routes: update
```

Чому:
- `update` — **стандартна дія** `ModelViewSet` (`PUT /books/<pk>/`, з
  `UpdateModelMixin`), а `partial_update` (`PATCH`) всередині викликає
  `self.update(..., partial=True)`;
- метод з тим самим ім'ям **перекриває** міксин, а `@action` робить з нього
  ще й окрему адресу. Router це ловить і відмовляється будувати адреси.

Заборонені імена для `@action` у `ModelViewSet`: `list`, `create`,
`retrieve`, `update`, `partial_update`, `destroy`.

Як правильно:
- інше ім'я: `def update_book(...)` або як у нас з уроку 27 —
  `update_price`;
- або `url_path` при іншому імені методу:
  `@action(detail=True, methods=['patch'], url_path='update')` +
  `def update_info(...)` → адреса все одно `/books/<pk>/update/`;
- або просто не писати — `PATCH /api/books/<pk>/` (`partial_update`)
  уже робить часткове оновлення, і права `IsOwnerOrReadOnly` там
  перевіряються.

### 2.9. Продовження `update` у викладача (20:51) — ручна перевірка власника

```python
    @action(detail=True, methods=['patch'])
    def update(self, request, pk=None):
        book = self.get_object()
        if book.owner != request.user and not book.owner.is_staff:
            return Response({"error": "Ви не є власником цієї книги"},
                            status=status.HTTP_403_FORBIDDEN)
        new_price = request.data.get('price')
```

Задум: змінювати може власник або адмін, інакше 403 зі своїм текстом.

#### Помилки

1. **`book.owner.is_staff` замість `request.user.is_staff`** — перевіряється,
   чи адмін **власник книги**, а не той, **хто робить запит**. Наслідок:
   книгу, яку створив адмін, може змінити **будь-який** користувач з токеном
   (`book.owner != request.user` → `True`, `not book.owner.is_staff` → `False`
   → умова `False` → пропускаємо). Тобто захист вимикається саме для
   найважливіших записів.
2. **`book.owner = None`** (старі книги, `SET_NULL` після видалення
   користувача) → `None.is_staff` → `AttributeError` → **500**.
3. **Перевірка дублює права.** `self.get_object()` уже викликав
   `IsOwnerOrReadOnly.has_object_permission` і для чужого власника
   повернув 403 («You do not have permission to perform this action»)
   **раніше**, ніж дійшло до `if`. Свій текст помилки так і не з'явиться.
   Правило: права — в одному місці, у класі `permissions`, а не `if` у
   кожній дії.
4. Ім'я `update` — конфлікт з router (розд. 2.8), сервер не запуститься.

Як мало б бути (якщо вже вручну):

```python
        if book.owner != request.user and not request.user.is_staff:
```

а краще — прибрати `if` зовсім і покластися на `IsOwnerOrReadOnly`
(у нас: `obj.owner == request.user or request.user.is_staff`, розд. 2.6).
Свій текст 403 задається в класі прав атрибутом:

```python
class IsOwnerOrReadOnly(permissions.BasePermission):
    message = "Ви не є власником цієї книги"
```

### 2.10. Викладач перейменував дію на `update_price` (20:57)

```python
    @action(detail=True, methods=['patch'])
    def update_price(self, request, pk=None):
        book = self.get_object()
        if book.owner != request.user and not book.owner.is_staff:
            return Response({"error": "Ви не є власником цієї книги"},
                            status=status.HTTP_403_FORBIDDEN)
        new_price = request.data.get('price')
        # рядки 51–53 закриті підказкою PyCharm; видно лише хвіст:
        #   ... 'price'."}, status=status.HTTP_400_BAD_REQUEST)
        new...                                        # пишеться далі
```

- Конфлікт імен з розд. 2.8 **знято** — адреса тепер
  `/api/books/{pk}/update_price/`, сервер запуститься.
- Помилка `book.owner.is_staff` (розд. 2.9) **лишилась**.
- У нас `update_price` уже є з уроку 27 (розд. 14.4): перевірки ціни
  (порожня, не число, `NaN`, від'ємна, завелика) через `Decimal`, а
  власника перевіряє `IsOwnerOrReadOnly` через `get_object()` — окремий
  `if` не потрібен. Тест: власник → 200, чужий → 403 (через
  `has_object_permission`).
- Якщо в того самого класу вже є метод `update_price` (завдання уроку 27),
  друге визначення з тим самим ім'ям **мовчки замінить** перше — Python
  не попереджає (PyCharm підсвічує «Redeclared ... defined above»).

Кінець `update_price` у викладача (видно рядки 66–69):

```python
        return Response({
            "message": "Ціну успішно оновлено",
            "title": book.title,
            "new_price": book.price,
        }, status=status.HTTP_200_OK)
```

`status=HTTP_200_OK` можна не писати — це значення `Response` за
замовчуванням.

---

### 2.11. `django-cors-headers` (викладач, 21:02)

```
pip install django-cors-headers
Successfully installed django-cors-headers-4.9.0
```

У нас — у venv уроку 26, та сама версія 4.9.0. Ім'я для pip —
`django-cors-headers`, у коді — `corsheaders`.

#### Що таке CORS

**Same-Origin Policy** — правило браузера: JavaScript зі сторінки одного
**походження** (origin = схема + домен + порт) не може читати відповіді
з іншого походження.

```
http://localhost:3000   (React, фронтенд)
http://127.0.0.1:8028   (наш DRF)       ← інший порт = інше походження
```

Фронтенд робить `fetch("http://127.0.0.1:8028/api/books/")` → сервер
відповідає 200, але **браузер не віддає** відповідь скрипту:

```
Access to fetch ... has been blocked by CORS policy:
No 'Access-Control-Allow-Origin' header is present on the requested resource.
```

**CORS** (Cross-Origin Resource Sharing) — спосіб, яким **сервер**
каже браузеру «цьому походженню можна»: заголовок
`Access-Control-Allow-Origin: http://localhost:3000`.

Для «складних» запитів (`PUT`, `PATCH`, `DELETE`, заголовок
`Authorization: Bearer ...`, JSON) браузер спершу шле **preflight** —
`OPTIONS` з питанням «можна?», і лише після дозволу — сам запит. Тому з
JWT CORS потрібен майже завжди.

Важливо:
- CORS — захист **браузера** і **користувача**, не сервера. curl,
  Postman, мобільний застосунок, 1С, інший сервер на CORS не зважають;
- CORS **не** замінює автентифікацію і права — це окремий шар;
- помилка CORS видна лише в консолі браузера; у журналі Django запит
  може бути `200`.

#### Як зазвичай підключають (очікуємо далі у викладача)

```python
INSTALLED_APPS = [
    # ...
    "corsheaders",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",      # якомога вище, до CommonMiddleware
    "django.middleware.common.CommonMiddleware",
    # ...
]

CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
```

| Налаштування | Що |
|---|---|
| `CORS_ALLOWED_ORIGINS` | список дозволених походжень — **правильний** варіант |
| `CORS_ALLOWED_ORIGIN_REGEXES` | шаблони (`r"^https://\w+\.example\.com$"`) |
| `CORS_ALLOW_ALL_ORIGINS = True` | усім — лише для навчання / локально |
| `CORS_ALLOW_CREDENTIALS = True` | дозволити cookie (для сесій; JWT у заголовку цього не потребує) |
| `CORS_URLS_REGEX = r"^/api/.*$"` | CORS лише для API, не для адмінки |

Пастки:
- `CorsMiddleware` нижче `CommonMiddleware` → редирект `APPEND_SLASH`
  або інша відповідь піде без заголовків CORS;
- у `CORS_ALLOWED_ORIGINS` — без шляху і без `/` у кінці:
  `"http://localhost:3000"`, не `"http://localhost:3000/"`
  (бібліотека видасть помилку перевірки `corsheaders.E013`);
- `localhost` і `127.0.0.1` — **різні** походження.

Як у 1С: аналога в платформі немає — HTTP-сервіси 1С викликають сервери
та програми, а не JS з чужого сайту; CORS-заголовки, якщо треба, ставлять
вручну у відповіді (`Ответ.Заголовки.Вставить("Access-Control-Allow-Origin", ...)`)
або на рівні Apache/IIS.

### 2.12. Запуск сервера, 404 на корені (викладач, 21:06)

`http://127.0.0.1:8000/` → **Page not found (404)**, Django (`DEBUG = True`)
показує список адрес з `core1.urls`:

```
1. admin/
2. api/
3. api/token/ [name='token_obtain_pair']
4. api/token/refresh/ [name='token_refresh']
The empty path didn't match any of these.
```

Це не помилка: на `''` маршруту немає. Видно, що нові адреси токенів
підключились. Викладач далі йде в `/admin/` (набирає `127.0.0.1:8000/a…`).

У нас — порт **8028** і ще `api/shop/`:

```
cd "D:\PY\Урок 28\практика\core1"
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py createsuperuser
"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py runserver 8028
```

Користувачів у нашій базі немає — без `createsuperuser` в адмінку не
увійти і токен не отримати.

### 2.13. `/api/token/` у браузері і як виглядають токени (21:06)

У викладача: форма **Token Obtain Pair** (browsable API), ввів `user` і
пароль → відповідь:

```
HTTP 401 Unauthorized
Allow: POST, OPTIONS
WWW-Authenticate: Bearer realm="api"

{"detail": "No active account found with the given credentials"}
```

Тобто такого користувача немає, пароль не той або `is_active = False`.
simplejwt навмисно не каже, що саме, — щоб не підказувати зловмиснику,
які логіни існують. Створити користувача: `manage.py createsuperuser`
або в адмінці.

#### Наша пара токенів (згенеровано скриптом, без пароля)

У нашій базі користувачів не було — створено `demo` **без пароля**
(`set_unusable_password()`), токени видано напряму
`RefreshToken.for_user(user)` — так само роблять у тестах (урок 24, розд. 4.19).

```python
from rest_framework_simplejwt.tokens import RefreshToken

refresh = RefreshToken.for_user(user)
tokens = {"refresh": str(refresh), "access": str(refresh.access_token)}
```

`access` (231 символ):

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzk0OTQyNzI2LCJpYXQiOjE3OTQ5NDI0MjYsImp0aSI6IjcxNmQwZjhjODQyMTRiMTdiMmMwOTFjZDk4YWIyZDc3IiwidXNlcl9pZCI6IjIifQ
.Ql65-f9zlvy2-yo_atpFAIJRGLRaBlXiTyJ0r6lZTSE
```

Розкодовано (`base64url` → JSON):

| Частина | `access` | `refresh` |
|---|---|---|
| header | `{"alg": "HS256", "typ": "JWT"}` | те саме |
| `token_type` | `access` | `refresh` |
| `user_id` | `"2"` | `"2"` |
| `iat` (видано) | 21:07:06 | 21:07:06 |
| `exp` (діє до) | **21:12:06** — +5 хв (`ACCESS_TOKEN_LIFETIME`) | 21:07:06 **наступного дня** — +1 день |
| `jti` | `716d0f8c…` — унікальний id токена | `fcc5573e…` |
| signature | `Ql65-f9z…` | `kRqE6utC…` |

Що з цього видно:
- header і payload — **не зашифровані**: будь-хто розкодує їх без ключа
  (jwt.io або `base64`). Тому в payload — лише `user_id`, без пароля і
  email;
- підпис — HMAC-SHA256 від `header.payload` з `SECRET_KEY`. Змінити
  `user_id` на `"1"` можна, але підпис перестане збігатися → 401
  (`test_broken_token`, розд. 2.5);
- `user_id` — **рядок** `"2"`, не число (так у simplejwt 5.5);
- `jti` потрібен для чорного списку (`token_blacklist`): відкликають
  саме за ним;
- обидва токени `eyJ...` — бо `{"` у base64 завжди дає `eyJ`. Побачили
  `eyJ` у логах — майже напевно JWT.

Використати access:

```
curl.exe http://127.0.0.1:8028/api/books/ -H "Authorization: Bearer eyJhbGciOi..."
```

Через 5 хв — `401 {"detail": "Given token not valid for any token type", "code": "token_not_valid"}`;
тоді `POST /api/token/refresh/ {"refresh": "..."}` → новий access.

### 2.14. Postman: `POST /api/books/` з токеном (викладач, ~21:10)

Викладач відкрив Postman: `POST http://127.0.0.1:8000/api/books/`, вкладки
**Authorization** і **Body** позначені зеленою крапкою (заповнені).

Як налаштувати запит з JWT у Postman:

1. `POST http://127.0.0.1:8028/api/token/` → Body → **raw** → **JSON**:
   `{"username": "Admin", "password": "..."}` → Send → скопіювати `access`.
2. Новий запит `POST http://127.0.0.1:8028/api/books/`:
   - **Authorization** → Type **Bearer Token** → вставити `access`
     (Postman сам додасть заголовок `Authorization: Bearer ...`);
   - **Body** → raw → JSON:
     ```json
     {
         "title": "Мойсей",
         "author": "Іван Франко",
         "price": "120.00",
         "published_date": "1905-01-01T00:00:00Z",
         "category_name": "Поезія"
     }
     ```
3. Send → `201 Created`, у відповіді `"owner": "Admin"`.

Без токена → `401`; токен старший за 5 хв → `401 token_not_valid` →
повторити крок 1 або `POST /api/token/refresh/`.

Те саме без Postman — PowerShell:

```powershell
$t = Invoke-RestMethod -Method Post http://127.0.0.1:8028/api/token/ -ContentType "application/json" -Body (@{username="Admin"; password=(Read-Host "Пароль")} | ConvertTo-Json)
$h = @{Authorization = "Bearer $($t.access)"}
$b = @{title="Мойсей"; author="Іван Франко"; price="120.00"; published_date="1905-01-01T00:00:00Z"} | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8028/api/books/ -Headers $h -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($b))
```

#### Postman: токен підставляється сам

Щоб не копіювати `access` руками кожні 5 хвилин:

1. Запит **Get token** (`POST {{base}}/api/token/`, Body → raw → JSON з
   логіном/паролем) → вкладка **Scripts → Post-response** (у старих версіях
   — **Tests**):
   ```javascript
   pm.collectionVariables.set("access", pm.response.json().access);
   pm.collectionVariables.set("refresh", pm.response.json().refresh);
   ```
2. Колекція → **Variables**: `base = http://127.0.0.1:8028`.
3. Колекція → **Authorization** → Bearer Token → `{{access}}`; у кожному
   запиті Authorization → **Inherit auth from parent**.
4. Протух токен (401) → ще раз Send на **Get token** — усі запити вже з новим.

Набір запитів для перевірки уроку:

| Запит | Токен | Очікуємо |
|---|---|---|
| `GET {{base}}/api/books/` | без | 200 — читати можна всім |
| `POST {{base}}/api/books/` | без (Auth → No Auth) | 401 |
| `POST {{base}}/api/books/` | Admin | 201, `"owner": "Admin"` |
| `PATCH {{base}}/api/books/<id>/` `{"price": "150.00"}` | Admin | 200 |
| `PATCH` чужої книги | інший користувач | 403 |
| `POST {{base}}/api/books/<id>/discount/` `{"discount_percent": 10}` | Admin | 200 |
| `GET {{base}}/api/books/` | зіпсований токен (дописати `x`) | 401 |
| `POST {{base}}/api/token/refresh/` `{"refresh": "{{refresh}}"}` | — | 200, новий `access` |

Пастка: у Body обирати **raw + JSON** — інакше Postman шле `text/plain`,
і DRF відповідає `415 Unsupported Media Type`.

#### Урок безпеки просто на екрані

В історії Postman викладача видно запит до `api.telegram.org/bot<ТОКЕН>/deleteWebhook`
— **токен Telegram-бота повністю** в адресі, показаний на трансляції всім
слухачам. Хто його переписав — керує ботом (читає повідомлення, шле від
його імені). Що робити в такому разі: BotFather → `/revoke` → новий токен.

Правила (до теми уроку): токени й ключі — як паролі; не показувати на
скриншотах/трансляціях, не комітити, тримати в змінних оточення /
Postman Environment (`{{token}}`), після витоку — **відкликати**, а не
просто прибрати з екрана.

### 2.15. Postman у викладача: токен у Headers → 400 (21:13)

Викладач додав заголовок вручну — вкладка **Headers**:

| Key | Value |
|---|---|
| `Authorization` | `Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwi...` |

(те саме, що вкладка Authorization → Bearer Token — Postman лише формує
цей заголовок за нас; обидва способи разом не треба).

Відповідь:

```
Status: 400 Bad Request
{
    "author": ["This field is required."],
    "published_date": ["This field is required."]
}
```

**400 — це успіх автентифікації.** Порядок DRF (розд. 1.2): автентифікація
→ права → тротлінг → дія → серіалізатор. Якби токен не прийняли — було б
`401` і до серіалізатора не дійшло б. Тут токен прийнято, права пройдено,
а відмовив уже `serializer.is_valid()`: у Body бракує обов'язкових полів
`author` і `published_date` (`price` має `default=0`, `description` —
`blank=True`, тому їх DRF не вимагає).

Що дописати в Body (raw → JSON):

```json
{
    "title": "Мойсей",
    "author": "Іван Франко",
    "published_date": "1905-01-01T00:00:00Z"
}
```

→ `201 Created`.

Як читати коди при тестуванні API:

| Код | Де зупинилось | Що робити |
|---|---|---|
| 401 | автентифікація | токен відсутній / протух / зіпсований |
| 403 | права | токен ок, але не власник / не адмін |
| 429 | тротлінг | зачекати (`Retry-After`) |
| 400 | серіалізатор | дивитись, які поля в тілі відповіді |
| 415 | парсер | у Body не JSON (обрати raw → JSON) |
| 201 / 200 | усе пройшло | — |

### 2.16. Чим ще можна тестувати API з JWT (питання на занятті)

Postman — не єдиний спосіб. Усі нижче роблять одне: шлють заголовок
`Authorization: Bearer <access>`.

| Спосіб | Коли зручно |
|---|---|
| **`.http`-файл** у редакторі (VS Code + REST Client, PyCharm — HTTP Client вбудований) | запити лежать поруч з кодом, у git, токен підставляється сам |
| **browsable API** + `SessionAuthentication` | клацати в браузері, увійшовши через `/api-auth/login/` |
| **Swagger UI** (`drf-spectacular`) | кнопка **Authorize** → вставити токен; документація + тест в одному |
| **curl** / **PowerShell `Invoke-RestMethod`** | швидко з консолі, скрипти |
| **httpie** (`http POST :8028/api/token/ username=Admin password=...`) | як curl, але читабельніше |
| **Python `requests`** | інтеграційний скрипт, інший сервіс |
| **`APIClient` у тестах** | автоматично, при кожній зміні (розд. 2.5, 2.6) |

#### `.http`-файл — `практика/core1/api.http`

```http
@base = http://127.0.0.1:8028

### Отримати токени
# @name login
# @prompt username
# @prompt password
POST {{base}}/api/token/
Content-Type: application/json

{"username": "{{username}}", "password": "{{password}}"}

### Створити книгу з токеном
POST {{base}}/api/books/
Authorization: Bearer {{login.response.body.access}}
Content-Type: application/json

{"title": "Мойсей", "author": "Іван Франко", "published_date": "1905-01-01T00:00:00Z"}
```

- VS Code: розширення **REST Client** (humao.rest-client) → над кожним
  запитом з'являється **Send Request**;
- `# @name login` — дає відповіді ім'я; `{{login.response.body.access}}` —
  бере `access` з неї. Протух токен — ще раз Send на `login`;
- `# @prompt password` — пароль питає при запуску і **не зберігається** у
  файлі (файл можна комітити);
- у файлі 7 запитів: 200 без токена, 401, 201, 400, зіпсований токен,
  refresh.
- PyCharm HTTP Client синтаксис змінних інший: після запиту
  `> {% client.global.set("access", response.body.access) %}`, далі
  `Bearer {{access}}`.

#### Browsable API з логіном

Зараз у `DEFAULT_AUTHENTICATION_CLASSES` лише JWT — браузер токен не шле,
тому змінювати дані у browsable API не можна. Щоб можна було:

```python
'DEFAULT_AUTHENTICATION_CLASSES': (
    'rest_framework_simplejwt.authentication.JWTAuthentication',
    'rest_framework.authentication.SessionAuthentication',   # для браузера
),
```

```python
# core1/urls.py
path('api-auth/', include('rest_framework.urls')),   # кнопка Log in
```

JWT — першим, щоб анонім отримував 401, а не 403 (розд. 1.5). У нас **не
вмикали** — як у викладача.

#### Swagger UI

```
pip install drf-spectacular
```

```python
INSTALLED_APPS += ["drf_spectacular"]
REST_FRAMEWORK["DEFAULT_SCHEMA_CLASS"] = "drf_spectacular.openapi.AutoSchema"

# urls.py
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
```

`/api/docs/` → **Authorize** → вставити `access` → усі запити з токеном.
Те саме, що `/docs` у FastAPI (урок 7). Не ставили.

### 2.17. `.http`-файли по кроках: VS Code і PyCharm

#### VS Code + REST Client — `api.http`

1. **Розширення:** Ctrl+Shift+X → пошук `REST Client` (автор **Huachao Mao**,
   `humao.rest-client`) → Install. Або в терміналі:
   `code --install-extension humao.rest-client`.
2. Запустити сервер:
   `"D:\PY\Урок 26\практика\.venv\Scripts\python.exe" manage.py runserver 8028`.
3. Відкрити `Урок 28\практика\core1\api.http` — над кожним `###` з'явиться
   сіре посилання **Send Request**.
4. **Send Request** над запитом 1 (`login`) → угорі VS Code спитає
   `username`, потім `password` → праворуч відкриється вкладка
   **Response** з `200 OK` і `access`/`refresh`.
5. Далі **Send Request** над 2–7 — токен підставиться сам із
   `{{login.response.body.access}}`. Через 5 хв (401) — знову запит 1.

Корисне: Ctrl+Alt+R — надіслати запит під курсором; Ctrl+Alt+H — історія;
у відповіді праворуч видно статус, заголовки, час.

Синтаксис REST Client:

| Що | Як |
|---|---|
| розділювач запитів | `###` (текст після — коментар-назва) |
| змінна файлу | `@base = http://127.0.0.1:8028` → `{{base}}` |
| ім'я запиту | `# @name login` |
| значення з відповіді | `{{login.response.body.access}}` |
| спитати при запуску | `# @prompt password` → `{{password}}` |
| тіло | після **порожнього рядка** під заголовками |

#### PyCharm (Professional) — `api_pycharm.http`

HTTP Client вбудований лише в **Professional** (у викладача — так: є
конфігурація запуску Django). Синтаксис змінних інший — тому окремий файл.

Файли в `практика/core1`:

| Файл | Що | У git |
|---|---|---|
| `api_pycharm.http` | запити | так |
| `http-client.env.json` | `base`, `username` для оточення `dev` | так |
| `http-client.private.env.json` | `password` | **ні** — додано в `.gitignore` |

1. У `http-client.private.env.json` замінити `ВПИШІТЬ_ПАРОЛЬ` на свій пароль.
2. Відкрити `api_pycharm.http` → угорі списку **Run with: dev** обрати
   оточення `dev`.
3. Зелений ▶ біля запиту 1 → відповідь унизу, а скрипт

   ```
   > {%
       client.global.set("access", response.body.access);
       client.global.set("refresh", response.body.refresh);
   %}
   ```

   зберігає токени в глобальні змінні.
4. ▶ біля 2–7 — `{{access}}` підставиться. Запит 7 (refresh) сам оновлює
   `access`.

Різниця:

| | REST Client (VS Code) | HTTP Client (PyCharm) |
|---|---|---|
| взяти з відповіді | `{{login.response.body.access}}` | скрипт `> {% client.global.set(...) %}` → `{{access}}` |
| пароль | `# @prompt` — питає щоразу | `http-client.private.env.json` (не в git) |
| оточення (dev/prod) | `rest-client.environmentVariables` у settings.json | `http-client.env.json` |
| безкоштовно | так | лише Professional |

### 2.18. `Meta` у `Category` (викладач, 21:19)

```python
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Category Name")
    description = models.TextField(verbose_name="Category Description")

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"
```

```
python manage.py makemigrations   → books\migrations\0004_alter_category_options.py  ~ Change Meta options on category
python manage.py migrate          → Applying books.0004_alter_category_options... OK
```

- без `verbose_name_plural` адмінка пише «Categorys» (Django просто додає `s`);
- міграція є, хоча таблиця в БД не змінюється: Django відстежує **всі**
  опції моделі, міграція лише запам'ятовує новий стан (`AlterModelOptions`);
- у нас номер **`0007_alter_category_options`** (у нас більше своїх міграцій:
  `discount`, `owner`…); поля `name`/`description` лишились з нашими
  `verbose_name` («Назва», «Опис»), `Meta` — як у викладача.

### 2.19. Підключення CORS (наше, ще до викладача)

`core1/settings.py`:

```python
INSTALLED_APPS = [
    # ...
    "rest_framework_simplejwt",
    "corsheaders",
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',          # перший
    "django.middleware.security.SecurityMiddleware",
    # ...
]

CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]
```

Перевірка (сервер 8028, запити 8–10 у `api.http`):

| Запит | Відповідь |
|---|---|
| `GET` з `Origin: http://localhost:3000` | 200 + `access-control-allow-origin: http://localhost:3000` |
| `GET` з `Origin: http://evil.example` | 200, **без** заголовка CORS → браузер відповідь скрипту не віддасть |
| `OPTIONS` preflight (`Access-Control-Request-Method: POST`, `...-Headers: authorization, content-type`) | 200 + `allow-origin`, `allow-headers: accept, authorization, content-type, …`, `allow-methods: DELETE, GET, OPTIONS, PATCH, POST, PUT`, `max-age: 86400` |

Що видно:
- сервер **не блокує** чужий origin — відповідь 200 в обох випадках. Блокує
  **браузер**, коли не бачить дозволу (розд. 2.11). curl/Postman/REST Client
  отримують дані завжди;
- `authorization` у `allow-headers` за замовчуванням — тому JWT з фронтенду
  працює без додаткових налаштувань;
- `max-age: 86400` — браузер запам'ятовує дозвіл на добу і не шле preflight
  перед кожним запитом.

Тести: 38 OK. Сервер перезапущено з автоперезавантаженням
(раніше був `--noreload` — зміни `settings.py` не підхоплював).

### 2.20. Готова колекція Postman — `практика/core1/core1_jwt.postman_collection.json`

Імпорт: Postman → **Import** → перетягнути файл → з'явиться колекція
**core1 — JWT (урок 28)**.

Налаштування колекції (клік на назву колекції):
- **Variables**: `base = http://127.0.0.1:8028`, `username = Admin`,
  `password` — **порожній, вписати свій** (Current value), `access`,
  `refresh`, `book_id` — заповнюються самі;
- **Authorization**: Bearer Token `{{access}}` — усі запити успадковують
  (Inherit auth from parent); запити без токена мають `No Auth`.

12 запитів, у кожному — перевірка коду у вкладці **Scripts → Post-response**:

| № | Запит | Очікуємо | Скрипт ще |
|---|---|---|---|
| 1 | `POST /api/token/` | 200 | зберігає `access`, `refresh` |
| 2 | `GET /api/books/` без токена | 200 | |
| 3 | `POST /api/books/` без токена | 401 | |
| 4 | `POST /api/books/` з токеном | 201 | `owner == username`, зберігає `book_id` |
| 5 | `PATCH /api/books/{{book_id}}/` | 200 | |
| 6 | `POST .../{{book_id}}/discount/` | 200 | |
| 7 | `POST` без `author` | 400 | |
| 8 | зіпсований токен (`{{access}}x`) | 401 | |
| 9 | `POST /api/token/refresh/` | 200 | оновлює `access` |
| 10 | `DELETE /api/books/{{book_id}}/` | 204 | прибирає створену книгу |
| 11 | CORS `Origin: http://localhost:3000` | 200 | є `Access-Control-Allow-Origin` |
| 12 | CORS `Origin: http://evil.example` | 200 | немає заголовка |

Усі разом: колекція → **Run** (Runner) → Run — 12 запитів підряд, зелені
й червоні тести. Протух токен — запустити 1 ще раз.

Пароль у файл колекції не записаний (поле порожнє); у Postman вписувати
в **Current value** — воно лишається локально і не потрапляє в експорт
чи хмару.

**Пастка: «Something went wrong» при відкритті запиту після імпорту.**
Колекція імпортувалася, усі 12 запитів видно, але клік на запит дає
«Postman has encountered an error». Причина — Postman 11 чекає в кожному
скрипті поля `packages` (бібліотеки пакетів Postman); у файлі, написаному
вручну, його не було. Що виправлено у файлі:

```json
"script": {"type": "text/javascript", "exec": [...], "packages": {}, "requests": {}}
```

плюс `info._postman_id` (uuid) і `"response": []` у кожному запиті. Після
правки: стару колекцію видалити (… → **Delete**), імпортувати файл знову.
Якщо помилка лишилась — **Console** внизу ліворуч покаже, що саме не
сподобалось. Запасний шлях — `api.http` (розд. 2.17), там усе працює.
