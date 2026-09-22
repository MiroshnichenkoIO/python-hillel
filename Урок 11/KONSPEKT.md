# Урок 11 — Моделі та Django ORM з SQLite

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 10

### Що потрібно пам'ятати

**Головна думка уроку 10.** Flask/FastAPI — «мікрофреймворк + бібліотеки»,
які ми обирали і склеювали самі (FastAPI + Pydantic + SQLAlchemy + Alembic
+ psycopg). Django — **full-stack, batteries included**: ORM, міграції,
маршрути, шаблони, користувачі, адмінка й тести вже є і вже зшиті. Ціна —
робити «як у Django». Для тебе це знайомо: платформа 1С дає довідники,
форми і права з коробки, але живеш за її правилами.

**Скелет проєкту.** `django-admin startproject mysite` → `manage.py`
(пульт) + пакет `mysite/` (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`).
`python manage.py startapp blog` → застосунок: `models.py`, `views.py`,
`admin.py`, `apps.py`, `migrations/`, `tests.py`. Застосунок «вмикається»
рядком у `INSTALLED_APPS`. Проєкт — конфігурація, застосунок —
конкретна підсистема (як підсистема в 1С).

**`settings.py`** — один файл замість `db.py` + конфігів: `INSTALLED_APPS`,
`MIDDLEWARE`, `TEMPLATES`, `DATABASES` (SQLite: `ENGINE` +
`NAME = BASE_DIR / "db.sqlite3"`), `LANGUAGE_CODE = "uk"`,
`TIME_ZONE = "Europe/Kyiv"`, `DEBUG`, `SECRET_KEY`.

**Маршрути.** `urls.py` — список `path("posts/<int:pk>/", views.post_detail,
name="post_detail")`; кореневий `urls.py` підключає застосунок через
`include("blog.urls")`. `name=` потрібен для `{% url %}` і `reverse()` —
щоб не писати адреси руками.

**View** — функція `request → HttpResponse`: `HttpResponse("текст")`,
`render(request, "blog/post_list.html", {"posts": posts})`,
`get_object_or_404(Post, pk=pk)`, `JsonResponse(...)`.

**Шаблони.** DTL — «Jinja2 з обмеженнями»: `{{ }}`, `{% for %}`,
`{% extends %}`/`{% block %}`, `{% url 'name' pk %}`, але **без викликів
з дужками** (`post.author.username`, не `post.get_author()`), логіка — у
фільтрах і тегах. Jinja2 можна підключити другим бекендом (`jinja_site`).

**Модель (оглядово).** `class Post(models.Model)` — таблиця `blog_post`
(`<app>_<model>`), `id` додається сам, тип поля — з класу
(`CharField(max_length=...)`, `TextField`, `BooleanField`,
`DateTimeField(auto_now_add=True)`), `ForeignKey(..., on_delete=CASCADE,
related_name="posts")` — **одне** поле замість `author_id` +
`relationship`. `Meta.ordering`, `__str__`. Немає Session: `obj.save()` —
і UPDATE уже в базі. `blank` (форма) ≠ `null` (база).

**Міграції.** `makemigrations` порівнює моделі з **попередніми
міграціями** (не з базою) і пише `0001_initial.py`; `sqlmigrate` показує
SQL; `migrate` застосовує і записує в `django_migrations`. Файли міграцій
— під git. Індекс на FK Django створює сам.

**Адмінка.** `admin.site.register(Post, PostAdmin)`; `list_display`,
`list_filter`, `search_fields`, інлайни. `createsuperuser` або
`seed.py`. Ловушка заняття: зареєстрував модель, а `/admin/my_app/student/`
— 404, бо сервер не перезапустився / застосунок не в `INSTALLED_APPS`.

**Тести і shell.** `TestCase` + `self.client.get(...)`, окрема тестова
база. `python manage.py shell` — Python із завантаженим Django;
`print(qs.query)` показує SQL.

**MTV.** Model — дані, Template — вигляд, View — логіка між ними
(«контролер» у термінах MVC).

### Питання для самоперевірки

1. Чим проєкт відрізняється від застосунку і що станеться, якщо
   застосунок не додати в `INSTALLED_APPS`?
2. Навіщо `name=` у `path()`, якщо адреса й так є?
3. Що робить `get_object_or_404` і чому це краще за `try/except
   Post.DoesNotExist` у кожному view?
4. Чому в DTL не можна написати `{{ post.title.upper() }}` і як зробити
   те саме?
5. З чим порівнює моделі `makemigrations` — з базою чи з файлами міграцій?
   Що станеться, якщо видалити застосований файл міграції?
6. Де в Django «Session» із SQLAlchemy і як об'єднати кілька `save()` в
   одну транзакцію?
7. `blank=True` і `null=True` — коли яке ставити для `CharField`, а коли
   для `DateField`?

### Місток до уроку 11

В уроці 10 модель `Post` була однією з десяти тем — ми глянули на неї
«на бігу», у таблиці порівняння зі SQLAlchemy. У домашці ти вже написав
`Category` 1:N `Book`, `annotate(Count)` і `Q`, і побачив, що ORM — не
тільки `filter`.

Сьогодні модель і ORM — **єдина тема**. Що саме розберемо:

| Що | Що знаємо з уроків 9–10 | Що додасться |
|---|---|---|
| Поля | `CharField`, `TextField`, `Decimal`, `DateTime`, FK | усі основні типи, `choices`, `unique`, `db_index`, `default`, `validators` |
| `Meta` | `ordering` | `verbose_name`, `db_table`, `indexes`, `constraints`, `unique_together` |
| Зв'язки | 1:N через `ForeignKey` | **M:N** `ManyToManyField` (+ `through`), **1:1** `OneToOneField`, `on_delete` у варіантах |
| Запити | `filter`, `get`, `Q`, `annotate` | `exclude`, lookups (`__gte`, `__in`, `__icontains`, `__date`), `F`, `values`/`values_list`, `order_by`, зрізи, `exists`, `count` |
| Агрегати | `annotate(Count)` | `aggregate`, `Sum`/`Avg`/`Max`, `annotate` + `filter` = `HAVING` |
| N+1 | `select_related` згадували | `select_related` проти `prefetch_related` на реальних запитах |
| Запис | `save`, `create` | `bulk_create`, `update`, `get_or_create`, `update_or_create`, `delete` |
| Транзакції | «немає Session» | `transaction.atomic()` |
| Менеджери | `objects` | свій `Manager` / `QuerySet`-методи (`Book.objects.in_stock()`) |
| Міграції | цикл `makemigrations → migrate` | зміна поля, data migration (`RunPython`), `showmigrations` |
| SQL | `print(qs.query)` | `raw()`, `connection.queries`, як ORM лягає на SQLite з уроку 8 |

Ключ до всього уроку — **QuerySet лінивий**: `Book.objects.filter(...)` —
ще не запит, а опис запиту. У базу він летить при ітерації, `list()`,
`len()`, `.count()`, `.first()`, `.get()`. Тому ланцюжок
`.filter().exclude().order_by()[:10]` — один SQL, а `for b in books:
b.category.name` — N+1. У 1С аналог — «запит → результат → вибірка»:
запит ти лише *будуєш*, поки не викликав `Выполнить()`.

---

## 1. SQL-ін'єкція: чому ORM захищає і де діра лишається

В уроці 8 ми бачили ін'єкцію руками на `sqlite3`: склеїли рядок
`"... WHERE name = '" + user + "'"`, користувач ввів `x' OR '1'='1` — і
`WHERE` став завжди істинним. Лікування було одне: **параметри `?`**, а
не склейка. У Django те саме правило, але 95% часу його дотримується сам
ORM. Розберімо, де захищено, а де ні — на **живих прогонах по домашній
базі** (`Урок 10/homework`, 5 книг).

### 1.1. ORM `filter()` — безпечний завжди

```python
evil = "x' OR '1'='1"
Book.objects.filter(author=evil)
```

**Пастка сприйняття.** `print(qs.query)` показує страшне:

```sql
... WHERE "shop_book"."author" = x' OR '1'='1
```

Виглядає так, ніби рядок влетів у SQL голим. Але `qs.query` — це
**налагоджувальне уявлення**, а не те, що йде в базу. Реальний SQL
(`connection.queries[-1]["sql"]`):

```sql
... WHERE "shop_book"."author" = 'x'' OR ''1''=''1'
```

Апострофи **подвоєні** (`''`) — рядок став одним літералом-значенням.
Результат прогону: `rows = []` — жодна книга не знайдена, бо в базі
немає автора з таким дивним іменем. Ін'єкція не спрацювала.

**Важливо:** ніколи не суди про безпеку за `qs.query` — він для очей,
без екранування. Правду каже лише `connection.queries` (при `DEBUG=True`)
або лог бази. У 1С аналог — `qs.query` це «текст запиту в конструкторі»,
а `connection.queries` — «що реально пішло на SQL-сервер».

### 1.2. `raw()` — безпечний тільки з параметрами

`Book.objects.raw()` дозволяє свій SQL, коли ORM замало. Тут повертається
вся відповідальність уроку 8:

```python
# ПРАВИЛЬНО — %s і список параметрів, як ? у sqlite3
Book.objects.raw("SELECT * FROM shop_book WHERE author = %s", [evil])
# real SQL: ... WHERE author = 'x'' OR ''1''=''1'   → rows = []
```

```python
# ДІРА — f-string, склейка руками
Book.objects.raw(f"SELECT * FROM shop_book WHERE author = '{evil}'")
# real SQL: ... WHERE author = 'x' OR '1'='1'
# rows = 5  ← повернулися ВСІ книги. Ін'єкція спрацювала.
```

Прогон підтвердив: перший варіант — 0 рядків, другий — **всі 5**. Це
дослівно урок 8, лише `?` називається `%s`. Django **не екранує** те, що
ти сам вклеїв у рядок; `%s` — це не форматування Python, а плейсхолдер
драйвера (не плутати з `%`-форматуванням!).

### 1.3. `cursor.execute()` — найнижчий рівень, теж `%s`

Коли лізеш зовсім вниз, під ORM:

```python
with connection.cursor() as cur:
    cur.execute("SELECT count(*) FROM shop_book WHERE author = %s", [evil])
    cur.fetchone()   # (0,) — параметр екранований
```

Правило одне на всі три рівні: **значення — тільки через параметри,
ніколи через `+` чи f-string**.

### 1.4. Де діра лишається навіть в ORM: імена, не значення

Параметри захищають **значення**, але не **імена полів, таблиць чи
напрям сортування** — їх не можна передати як `%s`. Тому небезпечно
брати з запиту користувача назву поля:

```python
field = request.GET["sort"]                 # прийшло "price; DROP TABLE ..."
Book.objects.order_by(field)                # ⚠️ ім'я поля з рядка
```

Тут Django рятує **не екрануванням, а перевіркою**: він резолвить ім'я в
реальне поле моделі й падає, якщо такого нема. Прогон:

```
Book.objects.order_by("price; DROP TABLE shop_book")
→ FieldError: Cannot resolve keyword 'price; DROP TABLE shop_book' into field.
  Choices are: author, category, category_id, created_at, description, id, price, stock, title

Book.objects.filter(**{"author__evil": 1})
→ FieldError: Unsupported lookup 'evil' for CharField ...
```

Тобто навіть динамічне ім'я поля в ORM безпечне — воно мусить збігтися зі
схемою. **Але** в `raw()`/`cursor` імена ти вставляєш сам, і там така
перевірка зникає. Правильний патерн для «сортування з запиту» — білий
список:

```python
ALLOWED = {"price", "title", "created_at"}
field = request.GET.get("sort", "title")
if field not in ALLOWED:
    field = "title"
Book.objects.order_by(field)
```

### 1.5. Підсумок: карта безпеки Django

| Спосіб | Значення | Ім'я поля / SQL |
|---|---|---|
| `Book.objects.filter(x=v)` | ✅ параметр автоматично | ✅ перевірка по схемі (`FieldError`) |
| `order_by(field)`, `filter(**{...})` | ✅ | ✅ резолв у поле, інакше `FieldError` — але захисти **білим списком**, бо це логіка |
| `raw("... %s", [v])` / `cursor.execute("... %s", [v])` | ✅ параметр | ⚠️ ім'я/структуру пишеш сам — твоя відповідальність |
| `raw(f"... '{v}'")`, склейка `+` | ❌ **діра** | ❌ **діра** |
| `.extra(where=[...])`, сирі фрагменти | ⚠️ легко відкрити діру | ⚠️ |

**Три правила:**
1. За замовчуванням користуйся `filter`/`exclude`/`annotate` — вони
   параметризують усе самі.
2. Дійшло до `raw`/`cursor` — значення тільки через `%s` + список, як
   `?` в уроці 8. Ніколи не f-string зі значенням.
3. Ім'я поля/таблиці/`ORDER BY` з запиту користувача — тільки через
   білий список дозволених значень, бо його не параметризуєш.

**Чому взагалі ORM безпечніший за 1С-думку.** У 1С запити ти теж пишеш
текстом (`"ВЫБРАТЬ ... ГДЕ Товар = &товар"`) і передаєш значення через
`Параметры` (`&товар`) — це рівно `%s`/`?`. Django просто йде далі:
типовий запит ти взагалі не пишеш текстом, а описуєш методами, і текст
із параметрами будує сам — забути про `&параметр` ніде.

---

## 2. Практика уроку: проєкт `orm_lab`

Далі всі приклади — з живого проєкту `Урок 11/практика/orm_lab`
(застосунок `library`), щоб не чіпати домашній магазин. Домен навмисно
багатший за домашній, бо на ньому видно всі три види зв'язків:

```
Publisher ──1:N──> Book <──M:N──> Author
                    │  (через Authorship із роллю)
                    └──1:1──> BookDetail
```

У базі після `seed.py`: 3 видавництва, 6 авторів, 8 книг, 11 зв'язків
книга–автор, 2 картки деталей. Усі числа нижче — з реальних прогонів.

---

## 3. Поля моделі: типи й опції

### 3.1. Три речі, які робить тип поля

Клас поля в Django — не просто «тип колонки». Він відповідає за **три**
речі одразу, і плутанина тут — джерело більшості питань:

| | Що визначає тип поля |
|---|---|
| **У базі** | яка колонка створиться (`varchar(200)`, `integer`, `decimal`) |
| **У Python** | який тип поверне `book.price` (`str`, `int`, `Decimal`, `date`) |
| **У формі** | який віджет намалюється і як перевірятиметься введене |

Порівняй із SQLAlchemy з уроку 9: там тип брався з анотації
(`Mapped[str]`), а деталі — з `mapped_column(String(200))`. У Django
анотацій немає взагалі: **усе в класі поля**.

### 3.2. Повний перелік того, що знадобиться

**Рядки:**

| Поле | SQL | Коли |
|---|---|---|
| `CharField(max_length=200)` | `varchar(200)` | короткий рядок; `max_length` **обов'язковий** |
| `TextField()` | `text` | довгий текст, довжина не обмежена |
| `SlugField()` | `varchar(50)` | код для URL: літери, цифри, дефіс, підкреслення |
| `EmailField()` | `varchar(254)` | той самий `varchar` + перевірка формату у формі |
| `URLField()` | `varchar(200)` | те саме для посилань |

**Числа:**

| Поле | SQL | Коли |
|---|---|---|
| `IntegerField()` | `integer` | ціле зі знаком |
| `PositiveIntegerField()` | `integer unsigned CHECK ("x" >= 0)` | кількість, залишок |
| `PositiveSmallIntegerField()` | `smallint unsigned` | рік, дрібний лічильник |
| `BigIntegerField()` | `bigint` | великі числа |
| `DecimalField(max_digits, decimal_places)` | `decimal` | **гроші й усе точне** |
| `FloatField()` | `real` | виміри, координати — де похибка не страшна |

**Решта:**

| Поле | SQL | Коли |
|---|---|---|
| `BooleanField()` | `bool` | так/ні |
| `DateField()` | `date` | дата без часу |
| `DateTimeField()` | `datetime` | дата з часом |
| `TimeField()` / `DurationField()` | `time` / `bigint` | час доби / тривалість |
| `FileField` / `ImageField` | `varchar` | у базі **шлях**, сам файл — на диску |
| `JSONField()` | `text` (SQLite) / `jsonb` (PG) | напівструктуровані дані |
| `UUIDField()` | `char(32)` | ключ, який не вгадаєш |
| `ForeignKey` / `ManyToManyField` / `OneToOneField` | див. розділ 8 | зв'язки |

### 3.3. `DecimalField` — чому гроші тільки так

У твоїй домашці саме цей рядок:

```python
price = models.DecimalField(max_digits=10, decimal_places=2)
```

- `max_digits=10` — **усього** цифр (разом із копійками);
- `decimal_places=2` — з них після коми.

Тобто максимум `99 999 999.99`. Рахується не «до коми», а загалом — часта
помилка: `max_digits=2, decimal_places=2` дасть діапазон лише `0.99`.

**Чому не `FloatField`.** Прогін:

```python
total = 0.0
for _ in range(10):
    total += 0.1
```

```
float  : 0.1 × 10 = 0.9999999999999999   | == 1.0 ?  False
Decimal: 0.1 × 10 = 1.0                  | == 1   ?  True
```

`float` — двійковий дріб, і `0.1` у ньому не існує точно (як `1/3` у
десятковому). На сотні позицій чека похибка виповзе в копійки, і сума
не зійдеться. `Decimal` рахує **десятково**, як людина на папері.

У Python значення приходить як `Decimal`, не `float`:

```python
book.price   →  Decimal('350.00')
```

Тому не можна писати `book.price * 0.9` (Decimal × float — `TypeError`
в арифметиці з float у деяких операціях і втрата точності в інших).
Правильно — `book.price * Decimal("0.9")`.

**Округлення при записі.** `decimal_places=2` — не побажання:

```python
Book.objects.create(price=Decimal("10.999"))
→ з бази повертається Decimal('11.00')
```

Django заокруглює до заданої точності при збереженні.

**Що насправді лежить у SQLite.** Перевірка через `typeof()`:

```sql
SELECT price, typeof(price) FROM library_book;
→ 500     'integer'     ← ціна без копійок
→ 499.55  'real'        ← ціна з копійками
```

У SQLite **немає** типу `decimal` — у нього динамічна типізація
(пам'ятаєш з уроку 8: тип належить **значенню**, а не колонці). Django
пише число, а при читанні сам перетворює назад у `Decimal` — тому в
Python усе правильно. Але **точність на рівні бази тут не гарантована**:
на SQLite великі суми теоретично можуть постраждати. На PostgreSQL
`DecimalField` лягає в справжній `numeric` — ще один аргумент за переїзд.

**Аналогія з 1С:** тип «Число» з довжиною і точністю — це рівно
`max_digits` / `decimal_places`. Ти там теж ніколи не використовував би
двійковий float для суми документа.

### 3.4. Як SQLite зберігає інші типи

```sql
SELECT stock, typeof(stock), is_active, typeof(is_active),
       published, typeof(published) FROM library_book;
→ 3, 'integer'   True, 'integer'   '1934-01-01', 'text'
```

- **`BooleanField` — це `integer`** 0/1. Окремого `bool` у SQLite немає.
- **Дати — це `text`** (рядок ISO). Тому `published__year=1937` Django
  перетворює на роботу з підрядком/функцією, а не на нативне порівняння
  дат. На PostgreSQL це справжній тип `date`.

Django ховає цю різницю: у Python ти завжди отримуєш `datetime.date`,
`bool`, `Decimal`. Але коли лізеш у базу руками (`sqlite3`, DBeaver) —
бачиш саме сирі значення.

### 3.5. `PositiveIntegerField` — CHECK безкоштовно

```python
stock = models.PositiveIntegerField(default=0)
```

```sql
"stock" integer unsigned NOT NULL CHECK ("stock" >= 0)
```

Django **сам** додав `CHECK`. Тобто `stock = -1` база не пропустить —
не треба писати `CheckConstraint` руками. Для залишку на складі це саме
те, що треба.

### 3.6. `auto_now_add` і чому це не `default`

```python
created_at = models.DateTimeField(auto_now_add=True)
```

| Опція | Коли ставить значення | Чи можна перезаписати |
|---|---|---|
| `default=timezone.now` | при створенні, якщо не задано | так, можна передати своє |
| `auto_now_add=True` | при створенні, **завжди** | ні, поле стає нередагованим |
| `auto_now=True` | при **кожному** `save()` | ні |

`auto_now_add` робить поле `editable=False` — воно зникає з форм і
адмінки. Якщо треба мати змогу виставити дату вручну (імпорт старих
даних!) — бери `default=timezone.now`.

**Пастка:** обидві опції спрацьовують у Python при `save()`. Через
`QuerySet.update()` вони **не** спрацюють (див. розділ 11.3).

### 3.7. `SlugField` проти `CharField`

У домашці:

```python
slug = models.SlugField(unique=True)
```

Це `varchar(50)` плюс валідатор: тільки латиниця, цифри, `-` і `_`.
Потрібен для людських адрес (`/books/detektiv/` замість `/books/3/`).
За замовчуванням `max_length=50` — для довгих назв варто збільшити.

**Важливо:** валідатор працює лише у формі/`full_clean()`, база пропустить
що завгодно (див. 4.2). І `unique=True` тут не просто так: slug —
**природний ключ** з уроку 8, за ним шукають замість `id`.

### 3.2. Опції полів

```python
price = models.DecimalField("ціна", max_digits=8, decimal_places=2)
is_active = models.BooleanField("у продажу", default=True, db_index=True)
published = models.DateField("дата виходу", null=True, blank=True)
slug = models.SlugField("код", unique=True)
```

| Опція | Що робить | Де діє |
|---|---|---|
| перший позиційний аргумент | `verbose_name` — підпис | форма, адмінка |
| `default=` | значення за замовчуванням | Python при створенні |
| `null=True` | дозволити `NULL` | **база** |
| `blank=True` | дозволити порожнє | **форма/адмінка** |
| `unique=True` | `UNIQUE` | база |
| `db_index=True` | `CREATE INDEX` | база |
| `choices=` | список допустимих значень | форма + `get_..._display()` |
| `editable=False` | сховати з форм | форма |

**`null` проти `blank` — найчастіше питання.** Для рядків: `blank=True`
**без** `null=True` (порожній рядок замість `NULL`, щоб не було двох
різних «нічого»). Для чисел і дат: обидва разом.

### 3.3. `choices` — у базі код, на екрані підпис

```python
class Genre(models.TextChoices):
    DETECTIVE = "DET", "Детектив"
    FANTASY = "FAN", "Фентезі"
    SCIFI = "SCI", "Фантастика"
    CLASSIC = "CLS", "Класика"

genre = models.CharField(max_length=3, choices=Genre.choices, default=Genre.CLASSIC)
```

Прогін (`step_01_fields.py`):

```
book.genre               = FAN          ← у базі короткий код
book.get_genre_display() = Фентезі      ← метод з'являється САМ
фільтр по коду: 3                        ← filter(genre=Book.Genre.FANTASY)
```

Метод `get_<поле>_display()` Django створює автоматично. Фільтрувати
треба **за кодом**, не за підписом. Це рівно «Перелічення» з 1С: у базі
лежить посилання/код, користувач бачить синонім.

---

## 4. `Meta` — паспорт моделі

```python
class Meta:
    verbose_name = "книга"
    verbose_name_plural = "книги"
    ordering = ["title"]
    indexes = [models.Index(fields=["genre", "price"], name="book_genre_price_idx")]
    constraints = [
        models.CheckConstraint(condition=Q(price__gt=0), name="book_price_positive"),
        models.UniqueConstraint(fields=["title", "publisher"],
                                name="book_title_publisher_unique"),
    ]
```

Інтроспекція (`Book._meta`) з прогону:

```
verbose_name        : книга
verbose_name_plural : книги
db_table            : library_book      ← <застосунок>_<модель>
ordering            : ['title']
назва поля price    : ціна
```

### 4.1. Обмеження справді живуть у базі

```
Book.objects.create(title="Дарма", slug="free", price=0)
→ IntegrityError: CHECK constraint failed: book_price_positive

Book.objects.create(title="Смерть на Нілі", slug="nile-2", publisher=Фоліо)
→ IntegrityError: UNIQUE constraint failed: library_book.title, library_book.publisher_id

# але в ІНШОМУ видавництві — можна:
створено: 9 Смерть на Нілі / КСД
```

`UniqueConstraint(fields=["title", "publisher"])` — унікальність **пари**,
не кожного поля окремо. Це складений унікальний ключ з уроку 8.

**Важливо:** у Django 5.1+ аргумент називається `condition=`, а не
`check=` (старий варіант ще працює, але застарілий).

### 4.2. `full_clean()` — перевірка до походу в базу

```
draft = Book(title="Чернетка", slug="draft", price=10, genre="XXX")
draft.full_clean()
→ ValidationError: {'genre': ["Значення 'XXX' не є дозволеним вибором."]}
```

Дві різні речі:

| | Коли спрацьовує | Що кидає |
|---|---|---|
| `full_clean()` | у Python, **до** SQL | `ValidationError` (словник по полях) |
| обмеження бази | при `INSERT`/`UPDATE` | `IntegrityError` |

`save()` **не викликає** `full_clean()` сам — це роблять форми й адмінка.
Тому `choices` без форми базу не захищає: з `choices` можна записати
будь-який рядок через `objects.create()`. Хочеш гарантії — `CheckConstraint`.

Помилка прийшла українською, бо `LANGUAGE_CODE = "uk"`.

### 4.3. `auto_now_add` проти `auto_now`

```
created_at: 2026-09-18 16:37:04.280723+00:00   ← auto_now_add: лише при створенні
updated_at: 2026-09-18 16:37:04.280723+00:00
після save() updated_at: 2026-09-18 16:37:33.403856+00:00   ← auto_now: кожен save()
```

**Пастка:** `auto_now` спрацьовує на `save()`, але **не** на
`QuerySet.update()` — той іде в базу повз Python-модель.

---

## 5. Міграції на SQLite: чому файл такий страшний

`makemigrations` для нашої моделі дав:

```
+ Create model Author / Book / Publisher / Authorship / BookDetail
+ Add field authors to book
+ Create constraint authorship_unique on model authorship
+ Create index book_genre_price_idx on field(s) genre, price of model book
+ Create constraint book_price_positive on model book
```

А `sqlmigrate library 0001` показав таке:

```sql
CREATE TABLE "new__library_book" (... CONSTRAINT "book_price_positive" CHECK ("price" > '0'));
INSERT INTO "new__library_book" (...) SELECT ... FROM "library_book";
DROP TABLE "library_book";
ALTER TABLE "new__library_book" RENAME TO "library_book";
```

**Чому.** SQLite не вміє `ALTER TABLE ADD CONSTRAINT` — ми це знали ще з
уроку 8. Django обходить обмеження **перестворенням таблиці**: нова
таблиця → копіювання рядків → `DROP` старої → перейменування. На
PostgreSQL той самий `makemigrations` дав би простий `ALTER TABLE ADD
CONSTRAINT`.

Наслідки, які треба знати:

- На великій таблиці в SQLite будь-яка зміна обмеження — це **копія всіх
  даних**. На проді так не роблять; SQLite — для навчання й малих задач.
- Індекси в міграції перестворюються по кілька разів — це нормально,
  саме через перестворення таблиці.
- Django сам створив індекс на `author_id`, `book_id`, `publisher_id`
  (індекси на FK) і на `is_active` (бо `db_index=True`).

---

## 6. QuerySet лінивий: коли SQL справді летить

Це ядро уроку. Прогін `step_02_lazy.py`:

### 6.1. Побудова ланцюжка — 0 запитів

```python
qs = Book.objects.filter(is_active=True).exclude(stock=0).order_by("-price")
qs = qs.filter(price__lt=700)
```

```
запитів після трьох викликів: 0
тип qs: BookQuerySet
```

Кожен виклик повертає **новий** QuerySet із дописаною умовою. У базу —
нічого. Це «побудувати текст запиту» в 1С, поки не викликав `Выполнить()`.

### 6.2. Ітерація — один запит на весь ланцюжок

```
запитів: 1
SQL: SELECT ... FROM "library_book"
     WHERE ("library_book"."is_active" = 1
            AND NOT ("library_book"."stock" = 0)
            AND "library_book"."price" < '700')
     ORDER BY "library_book"."price" DESC
```

Чотири Python-виклики склалися в **один** SQL. `exclude` став `NOT`.

### 6.3. Кеш живе в об'єкті QuerySet

```
другий прохід по тому самому qs: запитів 0
два однакові Book.objects.filter(...) поспіль: запитів 2
```

Кеш прив'язаний до **конкретного об'єкта** QuerySet, а не до моделі.
Зберіг у змінну — ходи скільки хочеш; написав заново — новий запит.

### 6.4. Що саме «запускає» запит

| Дія | Запит? | SQL |
|---|---|---|
| `.filter()`, `.exclude()`, `.order_by()`, `.only()` | ні | — |
| `for x in qs`, `list(qs)` | так | повний `SELECT` |
| `len(qs)` | так | повний `SELECT` (тягне всі поля!) |
| `qs.count()` | так | `SELECT COUNT(*)` |
| `qs.exists()` | так | `SELECT 1 ... LIMIT 1` |
| `qs.first()` | так | `SELECT ... LIMIT 1` |
| `qs[2:5]` | так | `LIMIT 3 OFFSET 2` |

Реальні рядки з прогону:

```sql
count()  : SELECT COUNT(*) AS "__count" FROM "library_book"
exists() : SELECT 1 AS "a" FROM "library_book" WHERE "stock" = 0 LIMIT 1
зріз[2:5]: SELECT ... ORDER BY "price" ASC LIMIT 3 OFFSET 2
```

**Правило:** треба число — `count()`, треба «чи є хоч один» — `exists()`.
`len(qs)` і `if qs:` тягнуть усі рядки з усіма колонками.

**Але:** якщо ти **все одно** будеш ітерувати по `qs`, то `len(qs)`
дешевше за `qs.count()` — бо `count()` це **додатковий** запит.

---

## 7. Lookups: мова умов

Подвійне підкреслення `поле__умова=значення`. Прогони `step_03_lookups.py`:

### 7.1. Основні

```python
Book.objects.filter(price__gt=500)          # > ; є __gte __lt __lte
Book.objects.filter(title__icontains="на")  # LIKE '%на%', без регістру
Book.objects.filter(slug__startswith="ho")  # LIKE 'ho%' ; є __endswith
Book.objects.filter(genre__in=["DET", "SCI"])
Book.objects.filter(price__range=(400, 600))
Book.objects.filter(published__isnull=True)
Book.objects.filter(published__year=1937)   # є __month __day __date __week_day
```

### 7.2. ⚠️ Пастка SQLite: `icontains` не працює з кирилицею

```
authors__name__icontains='толкін'  → []              ← ПОРОЖНЬО!
authors__name__contains='Толкін'   → ['Володар перснів', 'Гобіт']
```

`LIKE` у SQLite ігнорує регістр **лише для латиниці** (ASCII). Для
кирилиці `icontains` поводиться як `contains`. Це обмеження **бази**, не
Django: у PostgreSQL той самий код працює правильно. Ще одна причина
переїхати на PostgreSQL, як ми робили в уроці 9.

### 7.3. Перехід по зв'язку через `__`

```python
Book.objects.filter(publisher__name="Фоліо")            # → JOIN на видавництво
Author.objects.filter(books__publisher__name="КСД")     # через два зв'язки
```

Це заміна `JOIN` з уроку 8 — Django будує його сам за шляхом полів. У 1С
це точка в запиті: `Книга.Издательство.Наименование`.

### 7.4. Один `filter` проти двох — різниця тільки на «багатьох»

```python
# одна й та сама участь: Морозов І перекладач
Book.objects.filter(authorship__role="TR", authorship__author__name__contains="Морозов")
→ ['Пікнік на узбіччі']

# різні участі: є перекладач І (окремо) є Стругацький
Book.objects.filter(authorship__role="TR").filter(authorship__author__name__contains="Стругацький")
→ ['Пікнік на узбіччі']

# одна участь: Стругацький І перекладач — такої немає
Book.objects.filter(authorship__role="TR", authorship__author__name__contains="Стругацький")
→ []
```

**Правило:** для зв'язку «до багатьох» два аргументи в **одному**
`filter()` вимагають, щоб умови збіглися на **одному й тому самому**
зв'язаному рядку. Два окремі `filter()` — це два окремі `JOIN`, умови
можуть спрацювати на різних рядках. Для звичайних полів різниці немає.

### 7.5. `Q` — АБО, І, НЕ

```python
Book.objects.filter(Q(price__lt=400) | Q(genre="SCI"))   # АБО
Book.objects.filter(Q(genre="FAN") & Q(stock__gt=0))     # І (= два аргументи)
Book.objects.filter(~Q(genre="DET"))                     # НЕ (= exclude)
```

Звичайні аргументи `filter(a=1, b=2)` — це завжди `AND`. Потрібен `OR` —
тільки `Q`. `Q` мають іти **перед** іменованими аргументами.

### 7.6. `F` — посилання на поле

```python
Book.objects.filter(pages__gt=F("price"))          # поле з полем
Book.objects.filter(slug="hobbit").update(stock=F("stock") + 5)
```

```sql
UPDATE "library_book" SET "stock" = ("library_book"."stock" + 5) WHERE "slug" = 'hobbit'
```

Рахує **база**, значення в Python не читається. Це рятує від гонки: два
паралельні процеси з `book.stock += 5; book.save()` загублять одне
оновлення, а з `F()` — ні. У 1С аналог — оновлення в запиті замість
«прочитав → змінив → записав».

### 7.7. `values` / `values_list` — без створення об'єктів

```python
Book.objects.values("title", "price")       # [{'title': ..., 'price': Decimal('360.00')}]
Book.objects.values_list("title", "stock")  # [('Важко бути богом', 1), ...]
Book.objects.values_list("title", flat=True)  # ['Важко бути богом', ...]
```

Найдешевший спосіб, коли об'єкти не потрібні: менше колонок у `SELECT`,
немає витрат на створення моделей.

### 7.8. ⚠️ Пастка: `distinct()` + `Meta.ordering`

```python
Book.objects.values_list("genre", flat=True).distinct()
→ ['DET', 'SCI', 'DET', 'FAN', 'FAN', 'SCI', 'DET', 'FAN']   ← 8 значень!
```

Чому — видно в SQL:

```sql
SELECT DISTINCT "library_book"."genre", "library_book"."title"   ← title тут зайвий!
FROM "library_book" ORDER BY "library_book"."title" ASC
```

`Meta.ordering = ["title"]` додав `title` у `SELECT` (бо за ним
сортують), і рядки стали унікальними **парами**. Лікування — скинути
сортування:

```python
Book.objects.order_by().values_list("genre", flat=True).distinct()
→ ['DET', 'FAN', 'SCI']
```

**Запам'ятати:** `order_by()` без аргументів **скидає** `Meta.ordering`.
Завжди роби так перед `distinct()` і перед `values().annotate()`.

---

## 8. Зв'язки: три види

### 8.1. `ForeignKey` — 1:N

```python
publisher = models.ForeignKey(
    Publisher, on_delete=models.PROTECT, related_name="books",
    null=True, blank=True,
)
```

```
book.publisher_id → 2                      ← колонка в таблиці, БЕЗ запиту
book.publisher    → А-ба-ба-га-ла-ма-га    ← об'єкт, окремий SELECT
```

Одне поле в Python — дві речі: колонка `publisher_id` і атрибут
`publisher`. У SQLAlchemy це були два окремі описи (`author_id` +
`relationship`). **Якщо потрібен лише ключ — бери `book.publisher_id`,
це безкоштовно.**

**Зворотний бік — менеджер, не список:**

```
type(ababa.books)  → RelatedManager
ababa.books.all()  → ['Володар перснів', 'Гобіт', 'Хроніки Нарнії']
ababa.books.count() → 3
ababa.books.filter(stock__gt=0) → ['Володар перснів', 'Гобіт']
```

Тому `ababa.books` без `.all()` — не список, ітерувати не можна.

**`on_delete` — обов'язковий аргумент:**

| Значення | Що при видаленні «батька» |
|---|---|
| `CASCADE` | видалити й дітей (таблична частина в 1С) |
| `PROTECT` | заборонити, кинути `ProtectedError` |
| `SET_NULL` | поставити `NULL` (потрібен `null=True`) |
| `SET_DEFAULT` | поставити `default` |
| `RESTRICT` | як `PROTECT`, але м'якше в складних каскадах |
| `DO_NOTHING` | нічого (ризик «висячих» ключів) |

Прогін із `PROTECT`:

```
ababa.delete()
→ ProtectedError: Cannot delete some instances of model 'Publisher'
  because they are referenced through protected foreign keys
```

**Важливо:** каскад робить **Django**, а не база (крім `DO_NOTHING`).
Django спершу вибирає залежні рядки, потім видаляє — тому `delete()` на
великій вибірці може бути повільним.

### 8.2. `ManyToManyField` — M:N

```python
authors = models.ManyToManyField(Author, through="Authorship", related_name="books")
```

Django створює **третю таблицю**. Ми задали її явно (`through`), щоб
додати своє поле — роль:

```python
class Authorship(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    role = models.CharField(max_length=3, choices=Role.choices, default=Role.AUTHOR)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["book", "author"],
                                               name="authorship_unique")]
```

```
picnic.authors.all() → ['Аркадій Стругацький', 'Борис Стругацький', 'Олег Морозов']

через Authorship (з ролями):
  Аркадій Стругацький    Автор
  Борис Стругацький      Співавтор
  Олег Морозов           Перекладач
```

Доступ до проміжних рядків — `picnic.authorship_set` (без `related_name`
ім'я за замовчуванням `<модель>_set`).

**Як додати зв'язок:**

```python
# 1) явно — працює завжди
Authorship.objects.create(book=picnic, author=lewis, role=Authorship.Role.TRANSLATOR)

# 2) add() з through_defaults — дозволено з Django 4.1
picnic.authors.add(lewis, through_defaults={"role": Authorship.Role.TRANSLATOR})

picnic.authors.remove(lewis)   # видаляє рядок проміжної таблиці
```

**Важливо:** у старих підручниках пишуть «з `through` метод `add()`
заборонений» — це було правдою **до Django 4.1**. У нас 6.1, `add()`
працює, якщо передати `through_defaults` для полів без `default`.

Це «Регістр відомостей» з 1С: два виміри (книга, автор) плюс ресурс
(роль), унікальність по парі вимірів.

### 8.3. `OneToOneField` — 1:1

```python
book = models.OneToOneField(Book, on_delete=models.CASCADE,
                            related_name="detail", primary_key=True)
```

```
book.detail.isbn → 978-617-585-001-1 | вага: 1400
narnia.detail    → RelatedObjectDoesNotExist   ← а не None!
книги без деталей: filter(detail__isnull=True) → 6 книг
```

Це `ForeignKey` з `unique=True`. `primary_key=True` робить `book_id`
одночасно первинним ключем — окремого `id` немає. Навіщо: винести
рідковживані або великі поля в окрему таблицю, щоб основний `SELECT` був
легшим.

**Пастка:** звернення до відсутнього боку 1:1 кидає
`RelatedObjectDoesNotExist`, а не повертає `None`. Перевіряти через
`hasattr(book, "detail")` або одразу фільтром `detail__isnull=True`.

### 8.4. Створення через зворотний бік

```python
ababa.books.create(title="Казки народів світу", slug="kazky", price=250)
# видавництво підставилось саме
```

---

## 9. Агрегати: `aggregate` і `annotate`

### 9.1. `aggregate` — одне число на всю вибірку

```python
Book.objects.aggregate(total=Count("id"), avg_price=Avg("price"),
                       max_price=Max("price"), on_stock=Sum("stock"))
```

```
total = 8 | avg_price = 467.50 | max_price = 700.00 | on_stock = 30
```

Повертає **словник**, не QuerySet — тобто запит виконується одразу.
Працює після `filter()`: `Book.objects.filter(genre="FAN").aggregate(Avg("price"))`
→ `{'price__avg': Decimal('573.333333333333')}`.

### 9.2. `annotate` — своє число до кожного рядка

```python
Publisher.objects.annotate(books_count=Count("books"),
                           total_stock=Sum("books__stock"),
                           avg_price=Avg("books__price"))
```

```
А-ба-ба-га-ла-ма-га    книг=3 склад=14 середня=573.33
КСД                    книг=3 склад=13 середня=363.33
Фоліо                  книг=2 склад=3  середня=475.00
```

Під капотом — `LEFT OUTER JOIN` + `GROUP BY`:

```sql
SELECT "library_publisher".*, COUNT("library_book"."id") AS "n"
FROM "library_publisher"
LEFT OUTER JOIN "library_book" ON ("library_publisher"."id" = "library_book"."publisher_id")
GROUP BY "library_publisher"."id", ...
```

Результат — звичайний QuerySet, тож ланцюжок продовжується.

### 9.3. ⚠️ Порядок `filter` і `annotate` міняє СЕНС

```python
# filter ДО annotate → WHERE: рахуємо лише книги в наявності
Publisher.objects.filter(books__stock__gt=0).annotate(n=Count("books"))
→ А-ба-ба-га-ла-ма-га n=2 | КСД n=3 | Фоліо n=1

# annotate ДО filter → HAVING: рахуємо ВСІ книги, потім відсіюємо видавництва
Publisher.objects.annotate(n=Count("books")).filter(books__stock__gt=0)
→ А-ба-ба-га-ла-ма-га n=6 | КСД n=9 | Фоліо n=2      ← числа роздулись!
```

Другий варіант дав `n=9` там, де книг лише 3 — бо другий `filter` додав
**ще один JOIN**, і рядки помножились. Правило:

- **фільтр на те, що рахуємо** → `filter()` **перед** `annotate()` (WHERE);
- **фільтр на результат підрахунку** → `filter()` **після** (HAVING):

```python
Publisher.objects.annotate(n=Count("books")).filter(n__gte=3)
→ ['А-ба-ба-га-ла-ма-га', 'КСД']     # у SQL справді HAVING
```

### 9.4. `Count` з умовою — замість двох запитів

```python
Publisher.objects.annotate(
    fantasy=Count("books", filter=Q(books__genre="FAN")),
    detective=Count("books", filter=Q(books__genre="DET")),
)
```

```
А-ба-ба-га-ла-ма-га    фентезі=3 детективів=0
КСД                    фентезі=0 детективів=1
Фоліо                  фентезі=0 детективів=2
```

### 9.5. ⚠️ Пастка подвійного JOIN: `distinct=True`

```python
Publisher.objects.annotate(n_books=Count("books"), n_authors=Count("books__authors"))
```

```
без distinct:              з distinct=True:
КСД   книг=6 авторів=6     КСД   книг=3 авторів=4
```

Два JOIN'и помножили рядки: 3 книги × авторів = 6 «книг». Щойно в
`annotate` більше одного агрегата по різних зв'язках — ставити
`Count(..., distinct=True)`. Це та сама «декартова» проблема з уроку 8.

### 9.6. Обчислювані поля через `F`

```python
Book.objects.annotate(stock_value=F("price") * F("stock")).order_by("-stock_value")
```

```
Гобіт                  420.00 × 12 = 5040
І не лишилось жодного  350.00 × 7  = 2450
```

### 9.6a. Практика на моделях викладача (`aggregates.py`)

**Повний набір функцій:**

```python
Student.objects.aggregate(Count("id"))  → {'id__count': 7}
Student.objects.aggregate(Avg("age"))   → {'age__avg': 24.428571428571427}
Student.objects.aggregate(Sum("age"))   → {'age__sum': 171}
Student.objects.aggregate(Min("age"))   → {'age__min': 15}
Student.objects.aggregate(Max("age"))   → {'age__max': 41}
```

Є ще `StdDev` і `Variance` (на SQLite потрібне розширення).

**Ім'я ключа.** За замовчуванням `<поле>__<функція>`; своє — читабельніше
і не ламається при зміні поля:

```python
Student.objects.aggregate(Avg("age"))            → {'age__avg': 24.43...}
Student.objects.aggregate(середній=Avg("age"))   → {'середній': 24.43...}
```

**Кілька агрегатів — один запит:**

```sql
SELECT COUNT("age") AS "n", AVG("age") AS "avg",
       MAX("age") AS "mx", MIN("age") AS "mn"
FROM "my_app_student"
```

```
чотири агрегати = 1 запит
```

**Типи результатів:**

| Функція | Тип у Python |
|---|---|
| `Count` | `int` |
| `Sum` | `int` (тип поля) |
| `Min` / `Max` | `int` (тип поля) |
| `Avg` | **`float`** — навіть для цілого поля |

Для грошей `Avg` над `DecimalField` поверне `Decimal` — не змішувати з
`float`.

### 9.6b. ⚠️ Пастка: порожня вибірка дає `None`, а не нуль

```python
empty = Student.objects.filter(age__gt=100)   # нікого

empty.aggregate(Count("id"))  → {'id__count': 0}      ← нуль
empty.aggregate(Avg("age"))   → {'age__avg': None}    ← None!
empty.aggregate(Sum("age"))   → {'age__sum': None}    ← None!
```

**`Count` дає 0, а `Sum`/`Avg`/`Min`/`Max` — `None`.** Це поведінка SQL:
сума «нічого» не визначена. У шаблоні це просто порожнє місце, а в коді:

```
empty.aggregate(Sum("age"))["age__sum"] + 1
→ TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
```

**Лікування — `Coalesce`** (та сама SQL-функція «перше не-`NULL`»):

```python
from django.db.models.functions import Coalesce

empty.aggregate(
    сума=Coalesce(Sum("age"), Value(0)),
    середній=Coalesce(Avg("age"), Value(0.0)),
)
→ {'сума': 0, 'середній': 0.0}
```

Типи в `Coalesce` мають збігатися: до `Sum` — `Value(0)`, до `Avg` —
`Value(0.0)`.

### 9.6c. Округлення й умовний підрахунок

```python
Student.objects.aggregate(середній=Round(Avg("age"), 2))
→ {'середній': 24.43}
```

Рахує **база**, не Python — тому в шаблон іде вже готове число.

```python
Student.objects.aggregate(
    усього=Count("id"),
    дорослих=Count("id", filter=Q(age__gte=18)),
    дітей=Count("id", filter=Q(age__lt=18)),
)
→ {'усього': 7, 'дорослих': 5, 'дітей': 2}
```

Три числа — **один** запит замість трьох окремих `count()`.

### 9.6d. `aggregate` обриває ланцюжок

```python
Student.objects.aggregate(Avg("age")).filter(age__gt=20)
→ AttributeError: 'dict' object has no attribute 'filter'
```

`aggregate()` повертає **словник**, а не QuerySet — тому він завжди
**останній** у ланцюжку. `annotate()` повертає QuerySet, тому після нього
можна продовжувати:

```python
Product.objects.aggregate(усього=Count("id"))        → {'усього': 5}

Product.objects.values("is_active").annotate(скільки=Count("id"))
→ {'is_active': True, 'скільки': 3}
  {'is_active': False, 'скільки': 2}
```

```sql
SELECT "is_active", COUNT("id") AS "скільки"
FROM "my_app_product" GROUP BY 1 ORDER BY 1 DESC
```

Різниця в одному реченні: **`aggregate` — підсумковий рядок унизу
звіту, `annotate` — колонка в самому звіті.**

### 9.7. `values().annotate()` = `GROUP BY` по полю

```python
Book.objects.values("genre").annotate(n=Count("id"), avg=Avg("price")).order_by("-n")
```

```
DET: книг=3 середня=433.33
FAN: книг=3 середня=573.33
SCI: книг=2 середня=370.00
```

Порядок важливий: `values()` **перед** `annotate()` — групувати за полем;
`annotate()` перед `values()` — інший сенс. І не забувай `order_by()`,
бо `Meta.ordering` знову підмішає `title` у `GROUP BY`.

---

## 10. N+1: головна ціна зручності

Прогін `step_06_nplus1.py` із лічильником запитів
(`CaptureQueriesContext`).

### 10.1. Хвороба

```python
for book in Book.objects.all():        # 8 книг
    book.publisher.name
```

```
запитів: 9     ← 1 на книги + 8 на видавництва
```

Кожне `book.publisher` — окремий `SELECT`. На 1000 книг це 1001 запит.

### 10.2. `select_related` — для `ForeignKey` і `OneToOne`

```python
for book in Book.objects.select_related("publisher"):
    book.publisher.name
```

```
запитів: 1 | JOIN у SQL: True
```

Один `SELECT` з `JOIN`, дані обох таблиць одразу.

**Для M:N не працює:**

```
Book.objects.select_related("authors")
→ FieldError: Invalid field name(s) given in select_related: 'authors'.
  Choices are: publisher, detail
```

### 10.3. `prefetch_related` — для M:N і зворотного 1:N

```python
for book in Book.objects.prefetch_related("authors"):
    [a.name for a in book.authors.all()]
```

```
без prefetch: 9 запитів
з prefetch  : 2 запити
```

Django робить **два** запити (книги; всі потрібні автори через `IN (...)`)
і склеює їх у Python. Це `selectinload` із SQLAlchemy.

**Разом:**

```python
Book.objects.select_related("publisher").prefetch_related("authors")
→ 2 запити замість 1 + 8 + 8 = 17
```

| Ситуація | Інструмент | Запитів |
|---|---|---|
| `ForeignKey` вперед, `OneToOne` | `select_related` | 1 (JOIN) |
| `ManyToMany` | `prefetch_related` | 2 |
| зворотний бік 1:N (`publisher.books`) | `prefetch_related` | 2 |

### 10.4. ⚠️ Пастка: `filter()` на зв'язку скидає кеш

```python
for book in Book.objects.prefetch_related("authors")[:3]:
    book.authors.filter(birth_year__gt=1900)   # ← знову в базу!
```

```
запитів: 5
```

`prefetch_related("authors")` наповнив кеш для `.all()`, а `.filter()` —
це **інший** запит. Правильно — покласти фільтр усередину `Prefetch`:

```python
Prefetch("authors", queryset=Author.objects.filter(birth_year__gt=1900),
         to_attr="young_authors")
# → 2 запити; читати через book.young_authors (звичайний список)
```

### 10.5. `only` / `defer` і `values_list`

```python
Book.objects.only("title")
→ SELECT "library_book"."id", "library_book"."title" FROM "library_book"
```

Але звернення до пропущеного поля — **ще один запит** на кожен об'єкт:

```
book = Book.objects.only("title").first(); book.description  → 2 запити
```

Найдешевше, коли об'єкти не потрібні:

```python
Book.objects.values_list("title", "publisher__name")   # 1 запит, без JOIN-моделей
→ [('І не лишилось жодного', 'КСД'), ('Важко бути богом', 'КСД')]
```

---

## 11. Запис: `save`, `update`, `bulk_create`, транзакції

Прогін `step_07_write.py` (скрипт прибирає за собою).

### 11.1. `save()` проти `create()`

```python
book = Book(title="Тест 1", slug="test-1", price=100); book.save()   # 1 запит
book = Book.objects.create(title="Тест 2", slug="test-2", price=200) # 1 запит
```

`create()` — просто скорочення «створити + зберегти».

### 11.2. `save()` переписує ВСІ колонки

```sql
UPDATE "library_book" SET "title" = 'Тест 1', "slug" = 'test-1', "genre" = 'CLS', "price" = ... 
```

```python
book.save(update_fields=["price"])
```

```sql
UPDATE "library_book" SET "price" = '170' WHERE "library_book"."id" = 11
```

`update_fields` — і швидше, і безпечніше при паралельній роботі.

### 11.3. `QuerySet.update()` — один UPDATE на всі рядки

```python
Book.objects.filter(slug__startswith="test-").update(stock=10)
→ оновлено рядків: 2 | запитів: 1
```

**Важливо:** `update()` іде в базу **повз** Python-модель. Не викликає
`save()`, не чіпає `auto_now`, не запускає сигнали. Швидко, але «тихо».

### 11.4. `F()` — рахує база

```sql
UPDATE "library_book" SET "stock" = ("library_book"."stock" + 3) WHERE "slug" = 'test-1'
```

### 11.5. `bulk_create` — один INSERT

```python
Book.objects.bulk_create([Book(...) for i in range(5)])
→ створено 5 книг, запитів: 1 | pk присвоєні: [13, 14, 15, 16, 17]
```

На SQLite і PostgreSQL первинні ключі повертаються. `bulk_create` **не
викликає** `save()` і сигнали — та сама «тиша», що в `update()`.

### 11.6. `get_or_create` / `update_or_create`

```python
Book.objects.get_or_create(slug="test-1", defaults={"title": "...", "price": 999})
→ ('Тест 1', created=False)     # знайшов, defaults ПРОІГНОРОВАНО

Book.objects.get_or_create(slug="test-3", defaults={"title": "Тест 3", "price": 300})
→ ('Тест 3', created=True)      # створив

Book.objects.update_or_create(slug="test-3", defaults={"title": "Тест 3 оновлений"})
→ ('Тест 3 оновлений', created=False)   # знайшов І оновив
```

Аргументи поза `defaults` — це **умова пошуку**, всередині `defaults` —
значення для створення. Саме так написаний `seed.py` у домашці.

### 11.7. Транзакція: або все, або нічого

```python
with transaction.atomic():
    Book.objects.create(title="У транзакції", slug="tx-ok", price=50)
    Book.objects.create(title="Погана ціна", slug="tx-bad", price=0)   # CHECK впаде
```

```
впало: CHECK constraint failed: book_price_positive
книг до: 16 | після: 16 — відкотилось усе
```

Ось де в Django «Session» із SQLAlchemy. За замовчуванням **кожен
запит — своя транзакція** (autocommit). Треба об'єднати — `atomic()`.

**Важливо:** після `IntegrityError` усередині `atomic()` блок уже
зіпсований — ловити виняток треба **зовні** `with`, як у прикладі
(інакше `TransactionManagementError`). Це той самий `rollback()` після
`IntegrityError` з уроку 9.

### 11.8. `delete()` звітує, що видалив

```python
Book.objects.filter(slug__startswith="bulk-").delete()
→ (5, {'library.Book': 5})
```

---

## 12. Менеджери: що таке `objects`

Прогін `step_09_managers.py`.

### 12.1. `objects` — не магічне слово, а атрибут класу

```
Book.objects          → library.Book.objects
тип                   → ManagerFromBookQuerySet   (нащадок models.Manager)
Book.objects.all()    → BookQuerySet
Book.objects.filter() → BookQuerySet
методів у менеджера   → 77
```

**Менеджер — це «вхідні двері» до таблиці.** Сам він не вміє нічого
зберігати; його завдання — віддати QuerySet, з якого починається будь-який
запит. Далі працює вже QuerySet (розділ 6).

Ланцюжок такий:

```
Book            (клас-модель, опис таблиці)
 └─ .objects    (менеджер, вхідні двері)
     └─ .all() / .filter()   (QuerySet, ще не виконаний)
         └─ ітерація          (SQL іде в базу)
```

### 12.2. Менеджер живе на класі, а не на об'єкті

```
book.objects.all()
→ AttributeError: Manager isn't accessible via Book instances
```

Це навмисне обмеження Django. `Book.objects` — «всі книги»;
`book` — «ця книга». Якби менеджер був доступний з об'єкта, код
`book.objects.filter(...)` читався б так, ніби фільтруємо всередині
однієї книги, а насправді — по всій таблиці.

У 1С різниця та сама: `Справочники.Товары` (менеджер) проти
`СправочникОбъект.Товары` (конкретний елемент). Django просто робить її
помилкою на рівні мови.

### 12.3. Django додає `objects` сам — але не завжди

```python
class Ghost(models.Model):
    name = models.CharField(max_length=10)

Ghost.objects   # → library.Ghost.objects   (хоча ми його не писали!)
```

**Пастка.** Щойно ти оголосив **свій** менеджер під іншим іменем,
автоматичний `objects` **зникає**:

```python
class GhostTwo(models.Model):
    name = models.CharField(max_length=10)
    people = models.Manager()

GhostTwo.people                   # працює
hasattr(GhostTwo, "objects")      # False  ← objects більше немає!
```

Django додає `objects` **лише** якщо в моделі не оголошено жодного
менеджера. Тому, додаючи свій, майже завжди залишають і звичайний:

```python
objects = models.Manager()        # хай буде
special = MySpecialManager()
```

### 12.4. Два способи зробити свій менеджер

**Спосіб 1 — свій `QuerySet` + `as_manager()`** (те, що в нашій моделі):

```python
class BookQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def in_stock(self):
        return self.filter(stock__gt=0)

    def cheaper_than(self, limit):
        return self.filter(price__lt=limit)


class Book(models.Model):
    objects = BookQuerySet.as_manager()
```

```python
Book.objects.active().in_stock().cheaper_than(500)
```

```
запитів: 1
SQL: ... WHERE ("is_active" = 1 AND "stock" > 0 AND "price" < '500')
```

Три методи склалися в **один** SQL — бо кожен повертає QuerySet, і
ланцюжок не переривається.

**Спосіб 2 — свій `Manager` із підміною базової вибірки:**

```python
class AvailableBookManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_active=True, stock__gt=0)

    def total_value(self):
        return sum(b.price * b.stock for b in self.get_queryset())


class Book(models.Model):
    objects = BookQuerySet.as_manager()
    available = AvailableBookManager()
```

```
Book.objects.count()   → 8    (усі книги)
Book.available.count() → 6    (лише те, що можна купити)
```

`get_queryset()` підміняє **стартову** вибірку, а не результат. Тому
фільтри додаються поверх:

```python
Book.available.filter(genre="FAN")
→ WHERE ("is_active" = True AND "stock" > 0 AND "genre" = FAN)
```

### 12.5. Коли який спосіб

| | `QuerySet.as_manager()` | `Manager` з `get_queryset()` |
|---|---|---|
| Методи ланцюжаться | **так** | ні |
| Підміняє базову вибірку | ні | **так** |
| Для чого | іменовані фільтри (`.active()`) | окремий «погляд» на таблицю |

Різниця на практиці:

```python
Book.objects.active().in_stock()          # ✅ ланцюжок працює
Book.available.total_value()              # → Decimal('12650.00')
Book.available.total_value().filter(...)  # ❌ AttributeError: 'Decimal' has no 'filter'
```

Метод `Manager`'а повертає що завгодно (тут `Decimal`) і на цьому
ланцюжок закінчується. Метод `QuerySet`'а повертає QuerySet — і його
можна продовжувати.

Є і третій, комбінований шлях: `Manager.from_queryset(BookQuerySet)` —
менеджер, який має і свої методи, і всі методи QuerySet'а.

### 12.6. `_default_manager` і `_base_manager`

```
Book._default_manager : library.Book.objects
Book._base_manager    : library.Book._base_manager
усі менеджери         : ['objects', 'available']
```

- **`_default_manager`** — **перший оголошений** у класі. Саме його
  бере адмінка, `dumpdata`, `get_object_or_404` та інші місця, де
  Django сам вирішує, звідки взяти дані.
- **`_base_manager`** — «чистий» менеджер без фільтрів, для внутрішніх
  потреб (підвантаження зв'язків).

Порядок оголошення важить: якби `available` стояв **першим**, адмінка
показувала б лише 6 книг із 8.

### 12.7. Менеджери зв'язків

```
publisher.books    → RelatedManager        (зворотний бік ForeignKey)
author.books       → ManyRelatedManager    (ManyToMany)
```

Це теж менеджери, тому й потрібне `.all()`: `publisher.books` —
**двері**, а не список.

**Пастка:** зв'язок **не** використовує твій фільтруючий менеджер.

```
Book.available бачить книг : 6
publisher.books.all()      : ['Володар перснів', 'Гобіт', 'Хроніки Нарнії']
                                                          ↑ stock = 0, але вона тут є
```

Тому «м'яке видалення» через фільтруючий `_default_manager` — ненадійне
приховування: через зв'язок дані все одно видно.

### 12.8. Практичне правило

```python
Book.objects    # усі рядки: адмінка, звіти, міграції
Book.available  # вітрина магазину: лише те, що можна купити
```

**Перший (default) менеджер не має нічого ховати.** Інакше адмінка,
`dumpdata` і сторонній код бачитимуть неповні дані, і причину шукатимеш
довго.

**Міграція не потрібна.** Менеджер — це Python-код, не структура
таблиці:

```
python manage.py makemigrations --check --dry-run
→ No changes detected
```

(Виняток — `use_in_migrations = True`, коли менеджер потрібен усередині
data migration.)

Аналог у 1С — загальні модулі з типовими відборами: замість копіювати
`Заблокирован = Ложь` по всьому коду, один метод із назвою.

### 12.9. Де мають жити фільтри

Питання з заняття: у домашці фільтри лежать у `queries.py`, а у
викладача — у `managers.py` і `views.py`. Чому по-різному?

**Це не різні способи писати ORM — це різні місця запуску.**

`queries.py` у домашці — **самостійний скрипт**, який запускають через
`python queries.py`. Django його не викликає, тому файл мусить підняти
Django **сам**:

```python
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bookshop.settings")
django.setup()          # ← ось навіщо ці рядки
```

Саме тому імпорти моделей ідуть **після** `django.setup()` і з
`# noqa: E402`: до `setup()` застосунки ще не завантажені, і
`from shop.models import Book` впаде з
`AppRegistryNotReady`.

У `views.py` і `managers.py` цих рядків **немає і не повинно бути** —
там Django вже піднятий: процес стартував через `manage.py runserver`,
`settings` прочитані, застосунки зареєстровані.

**Карта: де що має лежати**

| Місце | Що туди кладуть | Хто викликає |
|---|---|---|
| `managers.py` (або `models.py`) | **правила предметної області**: «активний», «є в наявності», «повнолітній» | усі — views, admin, shell, скрипти |
| `views.py` | фільтри **цієї конкретної сторінки**: пошуковий запит із `request.GET`, пагінація | Django на HTTP-запит |
| `admin.py` (`get_queryset`) | що бачить адміністратор | адмінка |
| `queries.py` / `manage.py shell` | разові перевірки, звіти, навчальні прогони | ти руками |

Правило просте: **якщо умова повторюється більш ніж в одному місці або
має назву предметною мовою — їй місце в менеджері.** Якщо це разова
вибірка для однієї сторінки чи одного звіту — хай лишається там, де
використовується.

**Твої функції з `queries.py` — це вже готові методи менеджера**, просто
ще не переїхали. Порівняй:

```python
# queries.py — функція, яка приймає модель ззовні
def books_in_stock() -> QuerySet:
    return Book.objects.filter(stock__gt=0)

def cheap_books(limit: int) -> QuerySet:
    return Book.objects.filter(price__lt=limit)
```

```python
# managers.py — те саме, але живе на самій моделі
class BookQuerySet(models.QuerySet):
    def in_stock(self):
        return self.filter(stock__gt=0)

    def cheaper_than(self, limit):
        return self.filter(price__lt=limit)
```

Що змінюється після переїзду:

| | функція в `queries.py` | метод у `BookQuerySet` |
|---|---|---|
| Виклик | `books_in_stock()` | `Book.objects.in_stock()` |
| Комбінування | `cheap_books(500)` **і** `books_in_stock()` разом — ніяк, треба третю функцію | `Book.objects.in_stock().cheaper_than(500)` |
| Доступність | лише в цьому файлі | скрізь: view, admin, shell, шаблон-тег |
| Зв'язки | `category.books` про неї не знає | `category.books.in_stock()` — працює |

Останній рядок — головний. Функція `books_in_stock()` завжди починає з
`Book.objects`, тобто з **усієї** таблиці. Метод QuerySet починається з
того, що йому передали, — тому його можна причепити до будь-якого
ланцюжка, зокрема до зв'язку.

**Але `queries.py` не є помилкою.** Для домашки це правильний формат:
його завдання — **показати запити й SQL**, а не побудувати застосунок.
Він друкує `qs.query`, чого у справжньому view ніколи не роблять. Це
навчальний стенд, як `step_NN_*.py` у практиці.

---

## 13. Анатомія SELECT: SQL з уроку 8 → ORM

Тут збирається все докупи. Прогін `step_08_select.py` друкує
згенерований SQL для кожної частини запиту.

### 13.1. Загальна карта

| SQL (урок 8) | Django ORM |
|---|---|
| `SELECT колонки` | за замовчуванням усі; `only()`, `defer()`, `values()` |
| `SELECT DISTINCT` | `.distinct()` |
| `FROM таблиця` | `Модель.objects` |
| `JOIN` | перехід `__` у `filter`; `select_related()` |
| `WHERE` | `.filter()`, `.exclude()`, `Q` |
| `GROUP BY` | `.values(поле).annotate(...)` |
| `HAVING` | `.annotate(...).filter(агрегат__gte=...)` |
| `ORDER BY` | `.order_by()` (і `Meta.ordering`) |
| `LIMIT` / `OFFSET` | зріз `qs[0:10]` |
| `AS псевдонім` | ім'я аргумента в `annotate(n=...)` |
| підзапит `IN (SELECT ...)` | `.filter(поле__in=інший_qs)` |

### 13.2. `SELECT` — Django ніколи не пише `*`

```sql
SELECT "library_book"."id", "library_book"."title", "library_book"."slug",
       "library_book"."genre", ... , "library_book"."publisher_id"
FROM "library_book"
ORDER BY "library_book"."title" ASC
```

Усі колонки перелічені **явно**. Це навмисно: так результат не залежить
від порядку колонок у таблиці й не ламається після міграції. Плата —
тягнуться всі поля, зокрема важкий `description`.

Звузити вибірку:

```sql
only("title", "price")   → SELECT "id", "title", "price"            ← id завжди є
defer("description")     → усі, крім перелічених
values("title", "price") → SELECT "title" AS "title", "price" AS "price"
```

`only()` дає **об'єкти** з підвантаженою частиною полів (решта —
довантажиться зайвим запитом), `values()` — **словники** без об'єктів
узагалі.

### 13.3. `WHERE`

```sql
filter(genre="FAN", stock__gt=0)
→ WHERE ("genre" = FAN AND "stock" > 0)

filter(Q(price__lt=400) | Q(genre="SCI"))
→ WHERE ("price" < 400 OR "genre" = SCI)

exclude(genre="DET")
→ WHERE NOT ("genre" = DET)
```

(Нагадування з розділу 1: у `qs.query` значення показані без лапок —
це чорновик. У базу йде параметризований запит.)

### 13.4. `JOIN` — Django будує його сам

```sql
filter(publisher__name="Фоліо")
→ INNER JOIN "library_publisher" ON ("book"."publisher_id" = "publisher"."id")
  WHERE "library_publisher"."name" = Фоліо

select_related("publisher")
→ LEFT OUTER JOIN "library_publisher" ON (...)
  + колонки ОБОХ таблиць у SELECT
```

Дві різні ролі JOIN'а, які легко переплутати:

- **`filter(publisher__name=...)`** — JOIN, щоб **відібрати**. Колонки
  видавництва в результат **не потрапляють**; `book.publisher` усе одно
  зробить окремий запит.
- **`select_related("publisher")`** — JOIN, щоб **привезти дані**.
  Колонки видавництва в `SELECT` є, `book.publisher` безкоштовний.

Чому в першому випадку `INNER`, а в другому `LEFT OUTER`: `publisher` у
нас `null=True`. Для відбору книга без видавництва не підходить у
будь-якому разі (`INNER`), а от `select_related` не має права загубити
книги без видавництва — тому `LEFT`. Якби поле було `null=False`, Django
поставив би `INNER` і там.

### 13.5. `GROUP BY` і `HAVING`

```sql
order_by().values("genre").annotate(n=Count("id"))
→ SELECT "genre" AS "genre", COUNT("id") AS "n" FROM "library_book" GROUP BY 1

annotate(n=Count("books")).filter(n__gte=3)
→ SELECT "publisher".*, COUNT("book"."id") AS "n"
  FROM "library_publisher"
  LEFT OUTER JOIN "library_book" ON (...)
  GROUP BY "publisher"."id", "publisher"."name", "publisher"."country", "publisher"."founded"
  HAVING COUNT("library_book"."id") >= 3
```

Зверни увагу: у другому випадку в `GROUP BY` пішли **всі** колонки
видавництва — бо всі вони в `SELECT`. Це та сама вимога SQL з уроку 8:
що не під агрегатом, те має бути в `GROUP BY`. Django виконує її за тебе.

`GROUP BY 1` у першому прикладі — групування за **першою колонкою**
результату, скорочення SQLite.

### 13.6. `ORDER BY` + `LIMIT`

```sql
order_by("-price")[:3]
→ ORDER BY "library_book"."price" DESC LIMIT 3
```

Зріз `[2:5]` → `LIMIT 3 OFFSET 2`. Django **не** дозволяє фільтрувати
після зрізу (`qs[:3].filter(...)` — помилка), бо в SQL це неможливо без
підзапиту.

### 13.7. Обчислювані колонки в `SELECT`

```sql
annotate(value=F("price") * F("stock"))
→ ..., (CAST(("price" * "stock") AS NUMERIC)) AS "value"

annotate(caps=Upper("title"))
→ ..., UPPER("library_book"."title") AS "caps"

annotate(full=Concat("title", Value(" / "), "publisher__name"))
→ ..., (COALESCE("title", ) || COALESCE(...)) AS "full"
  + LEFT OUTER JOIN на видавництво
```

`django.db.models.functions` — це бібліотека SQL-функцій: `Upper`,
`Lower`, `Length`, `Concat`, `Coalesce`, `Cast`, `Round`, `Now`,
`TruncMonth`, `ExtractYear`. Рахує **база**, не Python.

**Пастка:** рядковий літерал у `Concat` треба загорнути в `Value(" / ")`,
інакше Django вважатиме його **іменем поля** і впаде з `FieldError`.

Зверни увагу, що `Concat` із полем видавництва сам додав `LEFT JOIN` —
Django тягне зв'язки автоматично скрізь, де бачить шлях через `__`.

### 13.8. Підзапит

```python
inner = Publisher.objects.filter(country="Україна").values("pk")
Book.objects.filter(publisher__in=inner)
```

```sql
WHERE "library_book"."publisher_id" IN (
    SELECT "U0"."id" AS "pk" FROM "library_publisher" "U0"
    WHERE "U0"."country" = Україна)
```

Внутрішній QuerySet **не виконується окремо** — він лягає підзапитом в
один SQL. Це саме той `IN (SELECT ...)` з уроку 8. Для складніших
випадків є `Subquery`, `OuterRef`, `Exists`.

### 13.9. Що повертає кожен варіант

| Виклик | Тип елемента | Коли брати |
|---|---|---|
| `.all()` / `.filter()` | `Book` (об'єкт моделі) | потрібні методи, зв'язки, `save()` |
| `.values("title")` | `dict` | віддати в JSON, у шаблон |
| `.values_list("title")` | `tuple` | компактно; `flat=True` — просто значення |
| `.aggregate(...)` | `dict` (одразу, не QuerySet) | підсумок по всій вибірці |
| `.annotate(n=...)` | `Book` + зайвий атрибут `n` | число поруч із кожним об'єктом |

Той самий результат трьома способами:

```python
[b.title for b in Book.objects.filter(genre="SCI")]   # ['Важко бути богом', ...]
Book.objects.filter(genre="SCI").values("title")      # [{'title': 'Важко бути богом'}, ...]
Book.objects.filter(genre="SCI").values_list("title", flat=True)  # ['Важко бути богом', ...]
```

Різниця — у ціні: об'єкти найдорожчі, `values_list` найдешевший.

### 13.10. `get()` — `SELECT`, який мусить дати рівно один рядок

```
get(slug="lotr")   → Володар перснів
get(slug="немає")  → Book.DoesNotExist
get(genre="FAN")   → MultipleObjectsReturned: get() returned more than one Book -- it returned 3!
```

`get()` — **не** `filter()[0]`. Він вимагає рівно одного рядка й кидає
виняток в обох крайніх випадках. Тому `get()` — лише по унікальному
полю (`pk`, `slug`). У view замість `try/except` — `get_object_or_404()`
з уроку 10.

Порівняй із SQLAlchemy: там `session.get(Book, 1)` повертав `None`,
якщо не знайшов. Django кидає `DoesNotExist` — це різна філософія, і на
цьому легко спіткнутись.

---

## 14. Пошук: анотації замість `icontains`

Прогін `step_10_search.py`.

### 14.1. Чому пошук по кирилиці мовчить

Перевірка прямо в SQLite:

```sql
LOWER('Толкін')            → 'Толкін'     ← не змінилось!
LOWER('Tolkien')           → 'tolkien'
'Толкін' LIKE '%толкін%'   → 0
'Tolkien' LIKE '%tolkien%' → 1
```

**SQLite виконує `LOWER`, `UPPER` і регістронезалежний `LIKE` лише для
латиниці (ASCII).** Python при цьому все вміє: `"Толкін".lower()` →
`"толкін"`.

Наслідок, який виглядає як «нічого не знайшлося»:

```python
Author.objects.filter(name__icontains="толкін")   → []
```

Помилки немає, виняток не кидається — просто порожньо. Найгірший вид
бага.

### 14.2. Лікування: віддати SQLite Python-ську `lower()`

SQLite дозволяє **підмінити** свої функції своїми ж, написаними на
Python:

```python
from django.db.backends.signals import connection_created
from django.dispatch import receiver


@receiver(connection_created)
def register_unicode_functions(sender, connection, **kwargs):
    """У справжньому проєкті — в apps.py, метод AppConfig.ready()."""
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "lower", 1, lambda s: s.lower() if s else s
        )
        connection.connection.create_function(
            "upper", 1, lambda s: s.upper() if s else s
        )
```

Тепер працює **явна анотація**:

```python
Author.objects.annotate(name_lower=Lower("name")).filter(name_lower__contains="толкін")
→ ['Джон Толкін']
```

```sql
WHERE LOWER("library_author"."name") LIKE %толкін% ESCAPE '\'
```

**⚠️ Але `icontains` це НЕ лікує:**

```python
Author.objects.filter(name__icontains="толкін")   → []   ← досі порожньо
```

Бо Django для `icontains` на SQLite генерує **просто `LIKE`**, без
виклику `LOWER()` — підміняти нема чого. Працює **тільки** явний
`annotate(Lower(...)) + __contains`.

Звідси практичне правило для навчальних проєктів на SQLite: **пошук
писати через анотацію, а запит користувача опускати в нижній регістр у
Python**.

### 14.3. Пошук по складеному полю

```python
Book.objects.annotate(
    haystack=Lower(Concat("title", Value(" "), "publisher__name"))
).filter(haystack__contains=needle)
```

```
'нілі' → ['Смерть на Нілі']
'ксд'  → ['І не лишилось жодного', 'Важко бути богом', 'Пікнік на узбіччі']
```

Анотація склеїла назву й видавництво в одне «сіно», і шукаємо голку в
ньому — один `SELECT`, без перебору в Python.

### 14.4. Пошук по кількох полях: `Q`

```python
def search(text):
    if not text.strip():
        return Book.objects.all()
    low = text.lower()
    return (
        Book.objects.annotate(
            t=Lower("title"), d=Lower("description"), a=Lower("authors__name")
        )
        .filter(Q(t__contains=low) | Q(d__contains=low) | Q(a__contains=low))
        .distinct()
    )
```

```
'крісті'      → ['І не лишилось жодного', 'Вбивство у «Східному експресі»', 'Смерть на Нілі']
'стругацький' → ['Важко бути богом', 'Пікнік на узбіччі']
запитів: 1
```

Три поля, перехід по M:N — і все одно **один запит**.

`.distinct()` тут обов'язковий: пошук іде через `authors`, тож книга з
трьома авторами інакше повернеться тричі.

### 14.5. Ранжування: спершу збіг у назві

```python
Book.objects.annotate(
    t=Lower("title"), d=Lower("description"),
    in_title=Case(
        When(t__contains=needle, then=Value(True)),
        default=Value(False),
        output_field=BooleanField(),
    ),
).filter(Q(t__contains=needle) | Q(d__contains=needle)).order_by("-in_title", "title")
```

`Case/When` — це `CASE WHEN ... THEN ... ELSE ... END` з уроку 8.
Анотація стає **звичайним полем**, за яким можна сортувати. Так роблять
просте ранжування: точний збіг → збіг у назві → збіг в описі.

### 14.6. Пошук за обчисленим, а не за збереженим

Анотація дозволяє шукати за тим, чого в таблиці немає:

```python
Book.objects.annotate(n=Count("authors")).filter(n__gt=1)
→ Пікнік на узбіччі (3), Важко бути богом (2)      # HAVING

Book.objects.annotate(value=F("price") * F("stock")).filter(value__gt=2000)
→ Гобіт (5040), І не лишилось жодного (2450)

Book.objects.annotate(n=Length("title")).filter(n__gt=20)
→ 'І не лишилось жодного' (21), 'Вбивство у «Східному експресі»' (30)
```

### 14.7. Порожній запит

```
search("") → 8 книг
```

Порожній рядок міститься в будь-якому тексті, тож фільтр пропустить усе.
Це не помилка, але у view треба явно перевіряти: **немає запиту — не
фільтруємо взагалі** (інакше `LIKE '%%'` даремно навантажує базу).

### 14.8. На PostgreSQL це все не потрібно

- `icontains` працює з кирилицею одразу;
- `django.contrib.postgres.search`: `SearchVector`, `SearchQuery`,
  `SearchRank` — справжній повнотекстовий пошук зі стемінгом;
- `TrigramSimilarity` — пошук із опечатками («Толкин» знайде «Толкін»).

Ще один пункт до переїзду на PostgreSQL в уроці 12.

---

## 15. Оптимізація запитів

Прогін `step_11_optimize.py` — кожен пункт із лічильником запитів.

Три правила, за спаданням користі:

1. **Менше запитів** — не ходити в базу в циклі.
2. **Менше даних** — не тягнути колонки й рядки, які не потрібні.
3. **Менше роботи** — те, що вміє база, робити в базі, а не в Python.

### 15.1. Не ходити в базу в циклі

```
погано: book.publisher.name у циклі          запитів:  9 |  7.8 мс
добре:  select_related('publisher')          запитів:  1 |  0.7 мс

погано: book.authors.all() у циклі           запитів:  9 |  2.4 мс
добре:  prefetch_related('authors')          запитів:  2 |  1.2 мс
```

На 8 книгах це 8 мс, на 10 000 — хвилини. Деталі — розділ 10.

### 15.2. Запис і оновлення пакетом

```
погано: 20 × Book.objects.create()           запитів: 20 |  3.4 мс
добре:  bulk_create(список)                  запитів:  1 |  1.3 мс

погано: цикл obj.save()                      запитів: 21 | 21.0 мс
добре:  update(stock=F("stock") + 1)         запитів:  1 |  0.9 мс
```

Оновлення в циклі — найдорожче з усього (21 мс на 20 рядках). Пам'ятай
ціну: `bulk_create` і `update()` **не викликають** `save()`, сигнали й
`auto_now`.

### 15.3. `in_bulk` замість `get()` у циклі

```python
Book.objects.in_bulk([1, 2, 3])   # → {1: <Book>, 2: <Book>, 3: <Book>}
```

```
погано: get() у циклі    запитів: 3
добре:  in_bulk(ids)     запитів: 1
```

Типовий випадок — маєш список `id` (з форми, з іншого запиту) і треба
дістати об'єкти.

### 15.4. Менше колонок

Довжина згенерованого SQL на тій самій вибірці:

```
all()          : 400 символів
only('title')  : 106 символів
values_list    :  75 символів
```

На 8 рядках непомітно, на 100 000 з `TextField` — суттєво. Правило:
**потрібні лише дані — бери `values_list`, потрібні об'єкти — `only`**.

### 15.5. `count()` / `exists()` — але з розумом

```python
Book.objects.count()               # SELECT COUNT(*)
Book.objects.filter(...).exists()  # SELECT 1 ... LIMIT 1
```

**Але не завжди.** Якщо рядки все одно будуть потрібні:

```python
books = Book.objects.filter(...)
print(books.count())        # ← ЗАЙВИЙ запит
for b in books: ...         # ← а тут другий

books = list(Book.objects.filter(...))
print(len(books))           # ← один запит на все
```

`count()` виграє тільки тоді, коли рядки **не** потрібні.

### 15.6. `iterator()` — коли рядків дуже багато

```python
for book in Book.objects.iterator(chunk_size=2000):
    ...
```

Не кешує результат: другий прохід піде в базу знову, зате не тримає всі
об'єкти в пам'яті. Для експорту мільйона рядків — обов'язково; для
списку на сторінці — шкідливо (кеш там якраз потрібен).

### 15.7. План виконання: `qs.explain()`

Django вміє показати, як база виконуватиме запит:

```python
Book.objects.filter(genre="FAN", price__gt=400).explain()
```

```
SEARCH library_book USING INDEX book_genre_price_idx (genre=? AND price>?)
```

`SEARCH ... USING INDEX` — індекс працює. А ось без індексу:

```python
Book.objects.filter(description__contains="Опис").explain()
```

```
SCAN library_book ...
```

**`SCAN` = повний перебір таблиці.** На 8 рядках байдуже, на мільйоні —
це і є «сторінка гальмує». Термінологія та сама, що в уроці 8.

### 15.8. Які індекси вже є

```sql
SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='library_book';
```

```
sqlite_autoindex_library_book_1      ← unique на slug
sqlite_autoindex_library_book_2      ← UniqueConstraint(title, publisher)
library_book_is_active_9ef762d6      ← db_index=True
library_book_publisher_id_40a14e76   ← Django сам, на ForeignKey
book_genre_price_idx                 ← наш Meta.indexes
```

Django створює індекси сам для `ForeignKey`, `unique=True` і
`db_index=True`. Решта — `Meta.indexes` руками, під конкретні запити.

### 15.9. Підсумок на реальному сценарії

Задача: список книг із видавництвом, авторами й кількістю авторів.

```python
# наївно — 25 запитів
for book in Book.objects.all():
    book.publisher.name
    [a.name for a in book.authors.all()]
    book.authors.count()
```

```python
# оптимізовано — 2 запити
Book.objects.select_related("publisher")
    .prefetch_related(Prefetch("authors", queryset=Author.objects.only("name")))
    .annotate(n=Count("authors"))
    .order_by("title")
```

```
наївно        запитів: 25 | 6.5 мс
оптимізовано  запитів:  2 | 2.0 мс
результати однакові: True
```

### 15.10. ⚠️ Пастка, знайдена під час цієї оптимізації

**`annotate()` скидає `Meta.ordering`.**

```
Meta.ordering моделі  : ['title']
ORDER BY у all()      : True
ORDER BY у annotate() : False       ← зник!
```

Тобто щойно ти додав `annotate()` заради оптимізації — **порядок рядків
став довільним**, без жодного попередження. Сторінка почне показувати
книги в незрозумілій послідовності, і причину шукатимеш довго.

Django робить це навмисно: `Meta.ordering` у запиті з `GROUP BY` псував
би групування (те саме, що з `distinct()` у розділі 7.8).

**Правило: після `annotate()` завжди дописуй `.order_by(...)` явно.**

### 15.11. Чим міряти

| Інструмент | Що дає |
|---|---|
| `connection.queries[-1]["sql"]` | останній реальний SQL (при `DEBUG=True`) |
| `CaptureQueriesContext(connection)` | порахувати запити всередині блоку |
| `qs.explain()` | план виконання: `SEARCH` чи `SCAN` |
| `django-debug-toolbar` | панель у браузері: усі запити сторінки, час, дублікати |
| `assertNumQueries(N)` у тесті | зафіксувати число запитів, щоб N+1 не повернувся |

Останнє — найцінніше на практиці: оптимізував один раз, закріпив тестом.

**Головне не забути:** оптимізація без виміру — здогадка. Спершу
порахуй запити, потім міняй код, потім порахуй знову.

---

## 16. Часті помилки

| Симптом | Причина | Лікування |
|---|---|---|
| `distinct()` не працює | `Meta.ordering` додав поле в `SELECT` | `.order_by().values_list(...).distinct()` |
| `icontains` не знаходить кирилицю | SQLite: `LIKE`/`LOWER` працюють лише з ASCII | `annotate(Lower(...)) + __contains` + своя `lower` (розділ 14), або PostgreSQL |
| `annotate` дає роздуті числа | два JOIN'и помножили рядки | `Count(..., distinct=True)` |
| `annotate(n=...).filter(...)` рахує не те | другий `filter` додав JOIN | `filter()` **перед** `annotate()` |
| Сторінка гальмує на списку | N+1 | `select_related` / `prefetch_related` |
| Після `annotate()` порядок рядків «поїхав» | `annotate()` скидає `Meta.ordering` | дописати `.order_by(...)` явно |
| `explain()` показує `SCAN` | немає індексу під цей фільтр | `db_index=True` або `Meta.indexes` |
| `prefetch_related` не допоміг | `.filter()` на зв'язку замість `.all()` | `Prefetch(queryset=..., to_attr=...)` |
| `RelatedObjectDoesNotExist` | немає боку 1:1 | `hasattr()` або `filter(detail__isnull=True)` |
| `auto_now` не оновився | писали через `QuerySet.update()` | `save()` або оновити поле явно |
| `TypeError: NoneType + int` після `Sum` | порожня вибірка → `Sum`/`Avg` дають `None` | `Coalesce(Sum(...), Value(0))` |
| `TypeError: 'RelatedManager' is not iterable` | забув `.all()` | `publisher.books.all()` |
| `choices` не завадив записати сміття | `save()` не викликає `full_clean()` | `CheckConstraint` або форма |
| `TransactionManagementError` | ловив `IntegrityError` усередині `atomic()` | ловити зовні `with` |
| `ProtectedError` | `on_delete=PROTECT` | видалити дітей або змінити стратегію |

---

## 17. Шпаргалка

```python
# Читання
Book.objects.all()                       # усі
Book.objects.get(pk=1)                   # один; DoesNotExist / MultipleObjectsReturned
Book.objects.filter(genre="FAN")         # вибірка (лінива!)
Book.objects.exclude(stock=0)            # NOT
Book.objects.filter(Q(a=1) | Q(b=2))     # OR
Book.objects.filter(pages__gt=F("price"))# поле з полем
Book.objects.order_by("-price", "title") # сортування; order_by() — скинути
Book.objects.count() / .exists() / .first() / .last()
Book.objects.values("title") / .values_list("title", flat=True)
Book.objects.filter(...)[:10]            # LIMIT

# Lookups
__gt __gte __lt __lte __in __range __isnull
__contains __icontains __startswith __endswith
__year __month __day __date
__зв'язок__поле                          # перехід по FK/M2M

# Зв'язки
book.publisher_id                        # безкоштовно
book.publisher                           # окремий SELECT
publisher.books.all()                    # зворотний бік — менеджер
book.authors.add(a, through_defaults={"role": "TR"})
book.authors.remove(a) / .clear() / .set([...])

# Проти N+1
.select_related("publisher")             # FK, 1:1 → JOIN
.prefetch_related("authors")             # M:N, зворотний 1:N → 2 запити
Prefetch("authors", queryset=..., to_attr="...")

# Агрегати
.aggregate(Avg("price"))                 # словник
.annotate(n=Count("books"))              # поле до кожного рядка
.annotate(n=Count("books", distinct=True))
.annotate(n=Count("books", filter=Q(...)))
.values("genre").annotate(n=Count("id")) # GROUP BY

# Запис
Book.objects.create(...)                 # створити
obj.save(update_fields=["price"])        # оновити точково
Book.objects.filter(...).update(stock=F("stock") + 1)   # масово, повз save()
Book.objects.bulk_create([...])          # один INSERT
Book.objects.get_or_create(slug="x", defaults={...})
Book.objects.update_or_create(slug="x", defaults={...})
obj.delete() / Book.objects.filter(...).delete()

with transaction.atomic():               # або все, або нічого
    ...

# Подивитись SQL
print(qs.query)                          # чорновик, БЕЗ екранування
connection.queries[-1]["sql"]            # реальний, при DEBUG=True
CaptureQueriesContext(connection)        # порахувати запити
```

---

## 18. Словник: 1С → Django ORM

| 1С | Django ORM |
|---|---|
| Довідник | модель (`models.Model`) |
| Реквізит | поле (`CharField`, `DecimalField`…) |
| Перелічення | `TextChoices` + `choices=` |
| Табличная часть | `ForeignKey` з `related_name` + `on_delete=CASCADE` |
| Регістр відомостей із ресурсом | проміжна модель `through` |
| Запит (текст) | QuerySet (ланцюжок методів) |
| `Выполнить()` | ітерація / `list()` / `count()` |
| `ГДЕ` | `.filter()` / `.exclude()` |
| `И` / `ИЛИ` / `НЕ` | `filter(a, b)` / `Q(..) \| Q(..)` / `~Q(..)` |
| `СГРУППИРОВАТЬ ПО` | `.values(...).annotate(...)` |
| `ИМЕЮЩИЕ` | `.annotate(...).filter(n__gte=...)` |
| `СОЕДИНЕНИЕ` | перехід `__` / `select_related` |
| `&Параметр` | параметр запиту (Django підставляє сам) |
| `Записать()` | `obj.save()` |
| `НачатьТранзакцию()` | `with transaction.atomic():` |
| Оновлення конфігурації БД | `makemigrations` + `migrate` |

---

## 19. Проєкт за викладачем: `практика/DjangoProject2`

Викладач веде **той самий приклад, що й на уроці 10**, тільки з іншими
даними: новий проєкт `DjangoProject2`, застосунок `my_app`, моделі
`Student` і `Product`. Нове порівняно з уроком 10 — окремий файл
**`managers.py`**.

### 19.1. Структура

```
Урок 11/практика/DjangoProject2/
├── manage.py
├── seed.py                    ← дані: admin/admin, 7 студентів, 5 товарів
├── queries.py                 ← демонстрація менеджерів
├── DjangoProject2/
│   ├── settings.py            ← my_app, DIRS=[BASE_DIR/'templates'], uk
│   └── urls.py                ← admin/ + include('my_app.urls')
├── my_app/
│   ├── models.py
│   ├── managers.py            ← НОВЕ: менеджери винесені окремо
│   ├── admin.py, urls.py, views.py
│   └── migrations/0001_initial.py
└── templates/my_app/index.html
```

**Чому `managers.py` окремо.** Менеджер — це логіка вибірок, а не опис
таблиці. Коли їх стає більше одного, `models.py` розбухає. Винесення в
окремий модуль — звичайна практика Django (так само роблять із
`forms.py`, `services.py`). Імпорт у моделі: `from .managers import
ActiveManager`.

### 19.2. ⚠️ Головна пастка `managers.py`: циклічний імпорт

Щойно `managers.py` з'явився окремо, виникає спокуса написати в ньому
`from .models import Student`. **Так не можна.** Перевірено на живому:

```python
# models.py
from .managers import ActiveManager      # ← models імпортує managers

# managers.py
from .models import Student              # ← managers імпортує models
```

```
ImportError: cannot import name 'Student' from partially initialized
module 'my_app.models' (most likely due to a circular import)
```

**Чому.** Python починає виконувати `models.py`, на рядку 2 йде в
`managers.py`, той просить `Student` назад із `models` — а `models` ще
не дійшов до оголошення класу. Модуль «частково ініціалізований».

**Як правильно.** Менеджеру **не потрібен** імпорт моделі — він знає її
сам:

```python
class ActiveManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_active=True)
        # модель доступна як self.model
```

```
Product.active_objects.model → <class 'my_app.models.Product'>
```

Якщо всередині менеджера **справді** потрібна інша модель — імпортувати
її **всередині методу** (не на рівні модуля) або через
`django.apps.apps.get_model("my_app", "Student")`.

Ознака в PyCharm: рядок `from .models import Student` підсвічений сірим
(«unused import») — бо жоден код його не використовує. Сірий імпорт тут
не просто зайвий, він **ламає запуск**.

### 19.3. Моделі

```python
from django.db import models

from .managers import ActiveManager, StudentQuerySet


class Student(models.Model):
    name = models.CharField(max_length=50)
    age = models.PositiveIntegerField(default=0)

    objects = StudentQuerySet.as_manager()

    def __str__(self):
        return f"{self.name}: {self.age} years old"


class Product(models.Model):
    name = models.CharField(max_length=50)
    is_active = models.BooleanField(default=True)

    objects = models.Manager()          # перший → default, бачить усе
    active_objects = ActiveManager()

    def __str__(self):
        return self.name
```

### 19.3a. Що таке `ActiveManager()` — по рядках

```python
class ActiveManager(models.Manager):          # 1. клас, нащадок Manager
    def get_queryset(self):                   # 2. підміняємо стартову вибірку
        return super().get_queryset().filter(is_active=True)   # 3.
```

```python
class Product(models.Model):
    ...
    active_objects = ActiveManager()          # 4. екземпляр як атрибут класу
```

**1. `ActiveManager` — це клас.** Ланцюг спадкування:

```
ActiveManager → Manager → BaseManagerFromQuerySet → BaseManager
```

Тобто ми беремо звичайний менеджер Django і **міняємо в ньому одну
річ** — стартову вибірку.

**2. `ActiveManager()` — створення екземпляра.** Важливо: сам по собі
цей екземпляр **ще нічого не знає про модель**:

```
loose = ActiveManager()
loose.model → None        ← моделі немає!
loose.name  → None
loose.all() → FieldError
```

Менеджер «оживає» лише тоді, коли його присвоїли атрибутом **усередині
класу моделі**. Django ловить це присвоєння (метод
`contribute_to_class`) і прив'язує менеджер до моделі:

```
Product.active_objects.model → <class 'my_app.models.Product'>
Product.active_objects.name  → 'active_objects'
```

Ім'я `active_objects` менеджер теж дізнається звідти — з імені змінної.
Саме тому менеджер не можна створити «десь збоку» і потім користуватись.

**3. `super().get_queryset()`** — «дай стандартну вибірку всіх рядків»
(це те, що робить звичайний `objects`). А `.filter(is_active=True)`
звужує її. Результат:

```
Product.objects.get_queryset().count()        → 5
Product.active_objects.get_queryset().count() → 3
SQL: ... WHERE "my_app_product"."is_active" = True
```

`get_queryset()` — це **точка входу кожного запиту** через цей менеджер.
Тому умова з'являється навіть там, де ми її не писали:
`Product.active_objects.filter(...)`, `.count()`, `.all()` — скрізь.

**4. ⚠️ Чому `super().get_queryset()`, а не просто `self.filter(...)`**

Спокуса написати коротше:

```python
def get_queryset(self):
    return self.filter(is_active=True)      # ← так НЕ можна
```

```
RecursionError: maximum recursion depth exceeded
```

Бо `Manager.filter()` усередині сам викликає `self.get_queryset().filter()`,
а наш `get_queryset()` знову кличе `self.filter()` — нескінченне коло.

**Ось де різниця з `StudentQuerySet`**, у якому `self.filter(...)`
цілком нормальний:

| | `self` — це | Чому |
|---|---|---|
| `ActiveManager.get_queryset()` | **Manager** | у менеджера `filter()` спирається на `get_queryset()` → рекурсія |
| `StudentQuerySet.adults()` | **QuerySet** | у QuerySet `filter()` просто дописує умову й повертає новий QuerySet |

Запам'ятати просто: **у Manager — `super().get_queryset().filter(...)`,
у QuerySet — `self.filter(...)`**.

### 19.4. `managers.py` — два підходи поруч

```python
from django.db import models


class ActiveManager(models.Manager):
    """Підміняє базову вибірку."""

    def get_queryset(self):
        return super().get_queryset().filter(is_active=True)


class StudentQuerySet(models.QuerySet):
    """Іменовані фільтри, які ланцюжаться."""

    def adults(self):
        return self.filter(age__gte=18)

    def older_than(self, age):
        return self.filter(age__gt=age)
```

### 19.5. Що показав прогін `queries.py`

**`ActiveManager` фільтрує сам, решта умов лягає поверх:**

```
Product.objects.count()        → 5    (усі)
Product.active_objects.count() → 3    (активні)

Product.active_objects.filter(name__startswith="Р")
→ WHERE ("is_active" = True AND "name" LIKE Р% ESCAPE '\')
```

Умову `is_active` ми не писали — її додав `get_queryset()`.

**`StudentQuerySet` ланцюжиться, і це один SELECT:**

```
Student.objects.adults().older_than(20)
→ WHERE ("age" >= 18 AND "age" > 20)
→ [Олена 21, Марія 25, Андрій 33, Дмитро 41]
```

Порядок методів не важить — усі умови з'єднуються через `AND`.

**Хто default:**

```
Product._default_manager : objects
усі менеджери Product    : ['objects', 'active_objects']
```

`objects` оголошений **першим**, тому адмінка показує всі 5 товарів. Якби
`active_objects` стояв першим, з адмінки зникли б два неактивні — **без
жодної помилки**, просто «дані пропали». Це найпідступніший наслідок
фільтруючого менеджера.

### 19.6. View і шаблон

```python
def students_view(request: HttpRequest) -> HttpResponse:
    context = {
        "title": "Студенти та товари",
        "students": Student.objects.adults().order_by("name"),
        "products": Product.active_objects.all(),
        "total": Student.objects.count(),
    }
    return render(request, "my_app/index.html", context)
```

Перевірка сторінок:

```
/          → 200   (HttpResponse без шаблону)
/students/ → 200
/admin/    → 302   (редирект на форму входу — так і має бути)
```

З 7 студентів на сторінці 5: Софія (17) і Наталія (15) відсіклись
`adults()`. З 5 товарів — 3 активні.

**Зверни увагу:** у шаблон пішов **QuerySet, а не список**. Він лінивий,
і SQL виконається лише коли DTL почне цикл `{% for %}`. Тому у view
можна спокійно будувати ланцюжки — бази це ще не торкається.

### 19.7. Наступний крок: `Author` 1:N `Book` + `annotate`

Викладач додав дві моделі й зв'язок:

```python
class Author(models.Model):
    name = models.CharField(max_length=50)

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=100)
    author = models.ForeignKey(
        Author, on_delete=models.CASCADE, related_name="books"
    )

    def __str__(self):
        return self.title
```

`related_name="books"` — саме завдяки йому в анотації можна писати
`Count("books")`. Без нього шлях називався б `book_set`.

**View:**

```python
def authors_view(request: HttpRequest) -> HttpResponse:
    authors = Author.objects.annotate(books_count=Count("books"))
    return render(request, "my_app/index.html", {"authors": authors})
```

**Шаблон** читає анотацію як звичайний атрибут:

```html
<li>{{ author }} — книг: {{ author.books_count }}</li>
```

**Сторінка `/authors/`:**

```
Агата Крісті — книг: 3
Джон Толкін — книг: 2
Клайв Льюїс — книг: 1
Ліна Костенко — книг: 0
```

**SQL:**

```sql
SELECT "my_app_author"."id", "my_app_author"."name",
       COUNT("my_app_book"."id") AS "books_count"
FROM "my_app_author"
LEFT OUTER JOIN "my_app_book" ON ("my_app_author"."id" = "my_app_book"."author_id")
GROUP BY "my_app_author"."id", "my_app_author"."name"
```

**Три речі, які тут варто помітити:**

1. **`LEFT OUTER JOIN`, а не `INNER`.** Тому Ліна Костенко, у якої книг
   немає, лишилась у списку з нулем. Якби Django узяв `INNER JOIN`, вона
   б просто зникла — і це виглядало б як загублені дані. Порівняй:

   ```python
   Author.objects.filter(books__isnull=False).annotate(n=Count("books"))
   → [('Агата Крісті', 3), ('Джон Толкін', 2), ('Клайв Льюїс', 1)]
   # Ліни Костенко немає — фільтр перетворив JOIN на INNER
   ```

2. **Анотація — звичайне поле.** За нею можна сортувати й фільтрувати:

   ```python
   authors.order_by("-books_count")       # найплодючіші першими
   authors.filter(books_count__gte=2)     # → HAVING у SQL (перевірено)
   ```

3. **Один запит на весь список.** Без `annotate` довелося б для кожного
   автора кликати `author.books.count()` — класичний N+1 (розділ 10).

**Пастка на майбутнє:** щойно в `annotate` з'явиться **другий** агрегат
по іншому зв'язку, числа роздуються через подвійний JOIN — рятує
`Count(..., distinct=True)` (розділ 9.5).

### 19.8. `select_related` — як воно працює

Прогін `select_related_demo.py` на `Book` → `Author` (6 книг).

**Без `select_related` — 1 + N запитів:**

```python
for book in Book.objects.all():
    book.author.name
```

```
запитів: 7
 1. SELECT "id", "title", "author_id" FROM "my_app_book"
 2. SELECT "id", "name" FROM "my_app_author" WHERE id = ...
 3. SELECT "id", "name" FROM "my_app_author" WHERE id = ...
 ... ще чотири таких
```

Перший запит приніс книги. Далі **кожне** звернення до `book.author` —
окремий похід у базу.

**З `select_related` — один запит:**

```python
for book in Book.objects.select_related("author"):
    book.author.name
```

```sql
SELECT "my_app_book"."id", "my_app_book"."title", "my_app_book"."author_id",
       "my_app_author"."id", "my_app_author"."name"
FROM "my_app_book"
INNER JOIN "my_app_author" ON ("my_app_book"."author_id" = "my_app_author"."id")
```

```
запитів: 1
```

**Що саме змінилось:**

| | без `select_related` | з `select_related` |
|---|---|---|
| Колонок у `SELECT` | 2 (лише книги) | 4 (книги **+** автор) |
| `JOIN` | немає | `INNER JOIN` |
| Запитів на 6 книг | 7 | **1** |

**Механізм у двох реченнях.** Django додає `JOIN` і тягне колонки
пов'язаної таблиці **в ту саму вибірку**. Отримавши рядок, він збирає з
цих колонок готовий об'єкт `Author` і кладе його в кеш книги — тому
`book.author` уже нікуди не йде.

Перевірка, що об'єкт справді готовий:

```
book = Book.objects.select_related("author").first()
book.author.name; book.author.id   → запитів: 0
```

**Три речі, які варто запам'ятати:**

1. **`book.author_id` безкоштовний завжди** — це колонка самої книги,
   `select_related` для неї не потрібен:

   ```
   book.author_id → запитів: 0
   ```

   Тому якщо треба лише ключ — не чіпай `book.author`.

2. **Кеш існує й без `select_related`, але на один об'єкт:**

   ```
   book.author.name; book.author.name   → запитів: 1
   ```

   Другий раз — із кеша цієї книги. Проблема саме в тому, що книг
   багато, і кеш у кожної свій.

3. **Працює тільки для `ForeignKey` і `OneToOneField`** — тобто там, де
   зв'язок веде до **одного** об'єкта:

   ```
   Book.objects.select_related("title")
   → FieldError: Non-relational field given in select_related: 'title'.
     Choices are: author

   Author.objects.select_related("books")
   → FieldError: Invalid field name(s) given in select_related: 'books'.
     Choices are: (none)
   ```

   Зворотний бік 1:N — це «багато», його в один рядок не покладеш.
   Для нього `prefetch_related`:

   ```
   for author in Author.objects.all(): author.books.all()            → 5 запитів
   for author in Author.objects.prefetch_related("books"): ...       → 2 запити
   ```

**Ланцюжок через кілька зв'язків** — через `__`:

```python
Book.objects.select_related("author__country")   # два JOIN одразу
```

**Ціна.** `select_related` — один запит, але рядки **ширші**: колонки
автора повторюються для кожної його книги. `prefetch_related` — два
запити, зате без дублювання. Для `ForeignKey` майже завжди вигідніший
`select_related`.

**View і шаблон:**

```python
def books_view(request: HttpRequest) -> HttpResponse:
    books = Book.objects.select_related("author")
    return render(request, "my_app/index.html", {"books": books})
```

```html
<li>{{ book.title }} — {{ book.author.name }}</li>
```

Сторінка `/books/` — 200, 6 книг з авторами. **`{{ book.author.name }}`
в шаблоні — це і є те місце, де без `select_related` виникає N+1**, і
помітити його найважче: у шаблоні запитів не видно.

### 19.9. Завдання: логістична система (4 таблиці)

Специфікація викладача (група, 18 вересня):

| Модель | Поля |
|---|---|
| `Warehouse` | `name`, `city`, `is_active` (`BooleanField`, default `True`) |
| `Product` | `sku` (`unique=True`), `title`, `base_price` (`DecimalField`) |
| `WarehouseStock` — M:N через проміжну модель | `warehouse` FK, `product` FK, `quantity`, `reserved_quantity` (`IntegerField`) |
| `Order` | `warehouse` FK, `created_at` (`auto_now_add`), `status` (`PENDING / PROCESSING / SHIPPED / CANCELLED`), `items` — через `OrderItem` (`product`, `quantity`, `price_at_order`) |

```
Warehouse ──1:N──> WarehouseStock <──N:1── Product
    │                                          │
    └──1:N──> Order ──1:N──> OrderItem ────────┘ (N:1)
```

**Фінальна версія `models.py`** — рівно за специфікацією, без зайвого.
Проєкт перестворено з нуля: одна міграція `0001_initial`, порожня база.

```python
class Warehouse(models.Model):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    objects = models.Manager()
    active_objects = ActiveManager()        # з managers.py викладача


class Product(models.Model):
    sku = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=200)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)


class WarehouseStock(models.Model):
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="stocks")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="stocks")
    quantity = models.IntegerField(default=0)
    reserved_quantity = models.IntegerField(default=0)


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Очікує"
        PROCESSING = "PROCESSING", "В обробці"
        SHIPPED = "SHIPPED", "Відвантажено"
        CANCELLED = "CANCELLED", "Скасовано"

    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="orders")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    quantity = models.PositiveIntegerField(default=1)
    price_at_order = models.DecimalField(max_digits=10, decimal_places=2)
```

**Що в базі після `migrate`** (`PRAGMA table_info`):

```
my_app_warehouse        id, name varchar(100), city varchar(100), is_active bool
my_app_product          id, sku varchar(50), title varchar(200), base_price decimal
my_app_warehousestock   id, quantity, reserved_quantity, product_id, warehouse_id
my_app_order            id, created_at datetime, status varchar(20), warehouse_id
my_app_orderitem        id, quantity unsigned, price_at_order decimal, order_id, product_id
```

**Рішення, які варто вміти пояснити:**

- **`WarehouseStock` — M:N через проміжну модель**, а не
  `ManyToManyField(Product)`: у зв'язку є власні дані (`quantity`,
  `reserved_quantity`), а голий M:N їх покласти нікуди. Те саме
  `OrderItem` для `Order`—`Product`. Регістр накопичення / таблична
  частина в 1С.
- **`price_at_order` дублює `base_price`** свідомо: ціна в товарі зміниться,
  а замовлення має лишитись із тією, що була на момент створення.
- **`on_delete`**: залишки без складу не мають сенсу — `CASCADE`; склад
  із замовленнями видаляти не можна — `PROTECT`; товар, що є в
  замовленнях, — теж `PROTECT`.
- **`status` — `TextChoices`**, а не окрема таблиця: у базі `'PENDING'`,
  на екрані `get_status_display()`.
- **`related_name`** з обох боків проміжних таблиць: `warehouse.stocks`,
  `product.stocks`, `order.items`, `product.order_items`.
- **`sku` — природний ключ** (`unique=True`): за ним шукають замість `id`.

### 19.10. Що ми пройшли дорогою (і навіщо це було)

Фінальна версія коротка, але по дорозі до неї ми на цих самих моделях
розібрали й **перевірили прогонами** усе, що записано в розділах вище:

| Що робили | Де в конспекті |
|---|---|
| `ActiveManager` і `get_queryset()`; циклічний імпорт `managers.py` ↔ `models.py`; `self.filter()` у менеджері → `RecursionError` | 19.2, 19.3a |
| `annotate(Count("books"))` — `LEFT OUTER JOIN`, автор без книг лишається з 0 | 19.7 |
| `select_related` по кроках: 7 запитів → 1, як колонки автора потрапляють у той самий `SELECT` | 19.8 |
| `unique=True` на непорожню таблицю: `default` падає на `UNIQUE`; рецепт `nullable → RunPython → unique` | 19.11 |
| `Decimal * float` → `TypeError`; SQLite зберігає `decimal` як `real`/`integer` | 3.3 |
| `CheckConstraint(reserved <= quantity)`; `available` як `@property` і як `F()`; резерв атомарно через `update(F())` | 7.6, 11.4 |
| `Sum(F("items__price") * F("items__quantity"))`; `Sum(..., filter=~Q(...))` через три зв'язки | 9 |
| Пастка: ім'я анотації не може збігатися з `@property` моделі (`available`) — `AttributeError` | нижче |
| `RenameModel` / `RenameField` руками, бо `makemigrations --noinput` зробить remove+add і втратить дані | нижче |

**Три пастки, знайдені на цьому завданні, яких немає вище:**

1. **Ім'я анотації = ім'я `@property`.** `Stock.objects.annotate(
   available=F("quantity") - F("reserved"))` при моделі з
   `@property available` падає з `AttributeError: can't set attribute` —
   Django намагається присвоїти анотацію об'єкту. Лікування — інше ім'я
   (`available_qty`) або не робити property.

2. **Перейменування — тільки руками.** `makemigrations` розпізнає rename
   лише в **інтерактивному** режимі («Did you rename…? [y/N]»). З
   `--noinput` або в CI він згенерує `RemoveField` + `AddField`, і дані
   колонки зникнуть. Для `Stock → WarehouseStock`, `price → base_price`
   тощо ми писали `RenameModel` / `RenameField` самі, а зміну кодів
   статусів (`NEW → PENDING`) — через `RunPython`.

3. **Видалення моделі — це `DROP TABLE`.** `DeleteModel` у міграції
   `0012` знищив `my_app_student`, `my_app_author`, `my_app_book` разом
   із даними, без запитань. Перед таким `migrate` на проді — бекап.

### 19.11. ⚠️ `unique=True` на таблицю, де вже є дані

Так додавали `sku`, коли в `Product` уже лежало 5 рядків. Обидва наївні
шляхи перевірені — не працюють.

**Спроба 1** — просто `sku = CharField(max_length=20, unique=True)`:

```
Field 'sku' on model 'product' not migrated:
it is impossible to add a non-nullable field without specifying a default.
```

**Спроба 2** — дати `default="SKU-000"`:

```
django.db.utils.IntegrityError: UNIQUE constraint failed: new__my_app_product.sku
```

`default` один на всіх — усі 5 рядків отримали однакове значення, а
поле унікальне.

**Правильно — три міграції:**

```
1. nullable     sku = CharField(max_length=20, null=True, blank=True)
2. RunPython    заповнити SKU-0001, SKU-0002, …
3. unique=True  sku = CharField(max_length=20, unique=True)
```

Data migration (крок 2):

```python
def fill_sku(apps, schema_editor):
    Product = apps.get_model("my_app", "Product")     # НЕ прямий імпорт!
    for number, product in enumerate(Product.objects.filter(sku__isnull=True), 1):
        product.sku = f"SKU-{number:04d}"
        product.save(update_fields=["sku"])


def clear_sku(apps, schema_editor):                     # зворотна дія
    apps.get_model("my_app", "Product").objects.update(sku=None)


class Migration(migrations.Migration):
    dependencies = [("my_app", "0004_product_sku")]
    operations = [migrations.RunPython(fill_sku, clear_sku)]
```

**Чому `apps.get_model()`, а не `from my_app.models import Product`:**
міграція описує модель **такою, якою вона була на цей момент історії**.
Прямий імпорт узяв би сьогоднішній клас — і міграція зламалася б, щойно
модель зміниться, а на чистій базі впала б зовсім.

У 1С те саме: зробити реквізит унікальним у довіднику з даними не можна,
поки не проставиш значення всім елементам.

### 19.12. Три задачі викладача на цих моделях

Код — у стилі домашки (без коментарів-пояснень), пояснення — тут.
Для задач у `Product` додано `is_active` (міграція `0002`), бо «активні
товари» без нього не зробити; `seed.py` підібраний так, щоб кожен товар
був окремим випадком.

#### Задача 1. Складний запит із `Q` та `annotate`

Умова: активні товари, у яких **(вільних по всіх складах < 5 АБО ціна >
2000) І є хоча б на одному складі в Києві з `quantity > 0`**.

```python
def products_to_watch() -> QuerySet:
    in_kyiv = WarehouseStock.objects.filter(
        product=OuterRef("pk"), warehouse__city="Київ", quantity__gt=0
    )
    return (
        Product.active_objects.annotate(
            free_total=Coalesce(
                Sum(F("stocks__quantity") - F("stocks__reserved_quantity")), 0
            ),
            in_kyiv=Exists(in_kyiv),
        )
        .filter(Q(free_total__lt=5) | Q(base_price__gt=2000), in_kyiv=True)
        .order_by("sku")
    )
```

Результат на тестових даних — рівно два товари, і кожен інший
відсіявся зі своєї причини:

| Товар | Вільно | Ціна | У Києві | Активний | Результат |
|---|---|---|---|---|---|
| Ноутбук | 8 | 32 000 | так | так | **✓** (ціна) |
| Рюкзак | 3 | 850 | так | так | **✓** (вільних < 5) |
| Зошит | 400 | 45 | так | так | — жодна з умов |
| Монітор | 7 | 9 500 | ні (Одеса) | так | — не в Києві |
| Ручка | 2 | 25 | Київ `qty=0` | так | — у Києві порожньо |
| Принтер | 3 | 7 800 | так | **ні** | — неактивний |
| Сервер | 0 | 150 000 | залишків немає | так | — не в Києві |

Один запит; у SQL — `LEFT OUTER JOIN` для суми, `EXISTS(...)` для Києва,
`HAVING` для `Q(...) | Q(...)`.

**Головна пастка задачі — умову «є в Києві» не можна робити через
`filter(stocks__warehouse__city="Київ")`.** Обидва варіанти перевірені:

```
filter ПІСЛЯ annotate → другий JOIN множить суму: Рюкзак free_total=6 замість 3
filter ДО annotate    → Sum рахує лише київські склади: занижена сума
                        для товару, що лежить і в Києві, і в Одесі
```

Обидва чіпають той самий JOIN, на якому стоїть `Sum`. **`Exists` з
`OuterRef`** — окремий підзапит: перевіряє Київ, не змінюючи JOIN для
суми. Це той випадок, коли підзапит правильніший за JOIN (урок 8).

`Coalesce(Sum(...), 0)` — щоб товар без залишків (Сервер) дав `0`, а не
`None`, і умова `< 5` на ньому хоча б обчислилась (розділ 9.6b).

#### Задача 2. Захист від race condition

Метод у менеджері `WarehouseStock`:

```python
def reserve(self, warehouse_id: int, product_id: int, quantity: int):
    with transaction.atomic():
        stock = self.select_for_update().get(
            warehouse_id=warehouse_id, product_id=product_id
        )
        available = stock.quantity - stock.reserved_quantity
        if available < quantity:
            raise InsufficientStock(f"вільно {available}, потрібно {quantity}")
        stock.reserved_quantity += quantity
        stock.save(update_fields=["reserved_quantity"])
        return stock
```

Прогін:

```
до:        quantity=10, reserved=2, вільно=8
резерв 3:  reserved=5, вільно=5
   BEGIN
   SELECT ... FROM "my_app_warehousestock" WHERE ...
   UPDATE "my_app_warehousestock" SET "reserved_quantity" = 5 WHERE ...
   COMMIT
резерв 100: InsufficientStock: вільно 5, потрібно 100
```

**Як це захищає від подвійного продажу.** Без блокування два запити
одночасно читають `reserved=2`, обидва бачать «вільно 8», обидва пишуть
`reserved=5` — продано 6, записано 3. `select_for_update()` перетворює
`SELECT` на `SELECT ... FOR UPDATE`: другий запит **чекає** на рядку,
поки перша транзакція не зробить `COMMIT`, і лише тоді читає вже
оновлене значення. `atomic()` обов'язковий — поза транзакцією
`select_for_update()` на PostgreSQL кидає `TransactionManagementError`
(на SQLite — ні, бо там він і так no-op: перевірено,
`connection.features.has_select_for_update → False`).

**⚠️ Чесно про SQLite.** У прогоні в `SELECT` немає `FOR UPDATE` —
SQLite цього не підтримує, і Django **мовчки** прибирає блокування.
Код правильний, але перевірити його ефект можна лише на PostgreSQL. На
SQLite від подвійного продажу рятує інше: база блокує **весь файл** на
запис на час транзакції, тому паралельних `UPDATE` там і так не буває.
Ще один пункт до переїзду на PostgreSQL в уроці 12.

Альтернатива без блокування — умова прямо в `UPDATE` (розділ 11.4):
`filter(pk=..., quantity__gte=F("reserved_quantity") + n).update(
reserved_quantity=F("reserved_quantity") + n)` — рахує база, один SQL,
але не повертає, *скільки* було вільно.

#### Задача 3. Звіт без N+1

```python
def orders_report_view(request: HttpRequest) -> HttpResponse:
    big_items = OrderItem.objects.filter(quantity__gt=1).select_related("product")
    orders = (
        Order.objects.select_related("warehouse")
        .prefetch_related(Prefetch("items", queryset=big_items))
        .order_by("-created_at")
    )
    return render(request, "my_app/orders.html", {"orders": orders})
```

```
без оптимізації: 15 запитів        (4 замовлення)
/orders/ -> 200 | 2 запити:
   SELECT ... FROM "my_app_order" INNER JOIN "my_app_warehouse" ...
   SELECT ... FROM "my_app_orderitem" INNER JOIN "my_app_product" ... WHERE quantity > 1 AND order_id IN (...)
```

Три інструменти в одному ланцюжку, кожен на своєму місці:

- `select_related("warehouse")` — FK «до одного» → `JOIN` у перший запит;
- `Prefetch("items", queryset=...)` — «до багатьох» → другий запит, і
  **фільтр `quantity > 1` живе всередині** нього (інакше
  `order.items.filter(...)` у шаблоні зробив би запит на кожне
  замовлення — розділ 10.4);
- `select_related("product")` **всередині** `queryset` Prefetch'а — товари
  приїжджають тим самим другим запитом, третього не потрібно.

Число запитів **не залежить** від кількості замовлень: на 4 — два, на
4 000 — два. Перевірка — `connection.queries` при `DEBUG=True`
(`task3_report_queries.py`).

## 20. Місток до уроку 12

Дані ми навчилися описувати й діставати. Далі — **показати й прийняти
їх від користувача**: форми (`Form`, `ModelForm`, `{% csrf_token %}`,
`form.is_valid()`), class-based views (`ListView`, `DetailView`,
`CreateView`) замість функцій, пагінація над нашими QuerySet і
`django.contrib.auth` для входу. А ще — переїзд `DATABASES` на
PostgreSQL, де `icontains` нарешті працюватиме з кирилицею.

---
