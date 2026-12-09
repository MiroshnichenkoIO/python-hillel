# Урок 10 — Django: вступ та налаштування проєкту з SQLite

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 9

### Що потрібно пам'ятати

**Три головні думки уроку 9.** ORM — це перекладач між світом об'єктів
і світом таблиць: клас = таблиця, атрибут = колонка, об'єкт = рядок.
Session — «робочий стіл» (unit of work): ти складаєш на нього об'єкти й
зміни, а SQL летить у базу одним пакетом на `commit()`. І третя: **зручність
ORM коштує запитів** — кожне `book.author` без `selectinload` — це окремий
`SELECT` (N+1).

**Три шари SQLAlchemy.** DBAPI (`psycopg`) → Core (`text()`, `select()`,
Engine з пулом з'єднань) → ORM (`DeclarativeBase`, `Mapped`,
`mapped_column`, `relationship`). URL `postgresql+psycopg://user:pass@host/db`
— діалект **плюс** драйвер; викладач писав `postgresql://` і тому потрібен
`psycopg2`.

**Модель.** `class Book(Base)` з `__tablename__`, `Mapped[int]` /
`Mapped[str | None]` визначають тип і `NULL`-ність, `mapped_column(...)` —
решту (`primary_key`, `ForeignKey`, `CheckConstraint`). `Base.metadata.
create_all()` створює **лише нові** таблиці і ніколи не робить `ALTER`.

**Session.** Стани об'єкта: transient → pending (`add`) → persistent
(після `flush`/`commit`) → detached (сесія закрита). `commit()` = `flush`
+ `COMMIT` + `expire` усіх атрибутів; після `IntegrityError` обов'язковий
`rollback()`, інакше сесія «зламана». `expire_on_commit=False` — щоб
об'єкти не перечитувались після коміту (викладач так і зробив).

**CRUD.** `session.get(Book, id)` — за ключем, через identity map;
`session.scalars(select(Book).where(...))` — вибірка об'єктів;
`session.execute(select(Book.title, func.count()))` — рядки-кортежі.
Update — просто змінити атрибут і `commit()`. Delete — `session.delete()`.

**Зв'язки.** `author_id: ForeignKey` (колонка) **плюс** `author:
relationship(back_populates="books")` (Python-атрибут) — у 1С це один
реквізит, тут два. `cascade="all, delete-orphan"` — таблична частина.
Лікування N+1: `selectinload` (два запити) або `joinedload` (один JOIN).

**FastAPI + SQLAlchemy.** `Depends(get_db)` з `yield` віддає сесію і
закриває її після відповіді; `model_config = ConfigDict(from_attributes=
True)` дозволяє Pydantic читати ORM-об'єкт.

**Alembic.** Міграції — «інструкції переходу» схеми: `alembic revision
--autogenerate`, `alembic upgrade head`, `downgrade -1`. Це «Оновити
конфігурацію БД» з 1С у вигляді файлів під git. Три копії структури:
класи, скрипти міграцій, жива база.

**Проєкт за викладачем (`bookshop/`).** `User` 1:N `Post`, `database.py`
з `echo=True`, `crud.py`, де кожна функція сама відкриває сесію, `main.py`
— сценарій create → get → update → delete; міграція в базі `shop_db`.

### Питання для самоперевірки

1. Що робить `session.commit()` окрім `COMMIT` у базі, і чому після нього
   `print(book.title)` може викликати ще один `SELECT`?
2. Ти змінив `Mapped[str]` на `Mapped[str | None]` і запустив
   `create_all()`. Що зміниться в базі?
3. Чим `book.author_id` відрізняється від `book.author`?
4. Що таке N+1 і яка різниця між `selectinload` і `joinedload`?
5. Навіщо `rollback()` після `IntegrityError`, якщо транзакція і так не
   пройшла?
6. Що означає `+psycopg` в URL і чому без нього викладачу знадобився
   `psycopg2-binary`?
7. Скільки «копій» структури бази існує при роботі з Alembic і хто
   відповідає за їхню синхронність?

### Місток до уроку 10

Порахуймо, скільки ми написали руками за уроки 7–9, щоб мати CRUD над
книжками через HTTP:

| Що | Де писали | Скільки |
|---|---|---|
| HTTP-сервер і маршрути | FastAPI (`@app.get`) | сам |
| Схеми запиту/відповіді | Pydantic | сам |
| Підключення до бази, сесії | `db.py` (Engine, `SessionLocal`) | сам |
| Моделі | `models.py` | сам |
| Міграції | Alembic (`init`, `env.py`, `target_metadata`) | сам |
| Користувачі, паролі, сесії входу | — | ще не писали |
| Інтерфейс для редагування даних | `/docs` (тільки для API) | — |

Кожен шматок ми **обирали й склеювали** самі: FastAPI + Pydantic +
SQLAlchemy + Alembic + psycopg. Це «мікрофреймворк + бібліотеки» —
підхід Flask/FastAPI. Він гнучкий, але кожен проєкт починається з тих
самих 200 рядків клею.

**Django — протилежний підхід.** Один фреймворк, у якому ORM, міграції,
маршрути, шаблони, користувачі з паролями, адмінка й тести **вже є** й
уже зшиті між собою. «Batteries included». Ціна — треба робити «як у
Django», а не «як хочеться». У 1С ти це вже бачив: платформа дає
довідники, форми, права й журнал реєстрації «з коробки», але жити треба
за її правилами. Сьогодні — знайомство: створити проєкт, зрозуміти, з
чого він складається, і побачити на SQLite, як усе те, що ми будували
три уроки, з'являється однією командою `migrate`.

---

## 1. Що таке Django і чим він відрізняється від Flask/FastAPI

**Django** — повнофункціональний (full-stack) веб-фреймворк, 2005 рік,
народився в редакції газети в Канзасі — звідси девіз «для перфекціоністів
із дедлайнами». Instagram, Pinterest, Mozilla, Disqus — на Django.

| | Flask (урок 6) | FastAPI (урок 7) | Django (сьогодні) |
|---|---|---|---|
| Тип | мікро | мікро, async | **full-stack** |
| Маршрути | `@app.route` | `@app.get` | `urls.py` — список `path()` |
| Шаблони | Jinja2 (окремо) | — | свій DTL (вбудовано) |
| ORM | обираєш (SQLAlchemy) | обираєш | **свій**, вбудований |
| Міграції | Alembic | Alembic | **вбудовані** |
| Валідація | руками / WTForms | Pydantic | Forms / ModelForm |
| Користувачі, вхід | Flask-Login | руками | **`django.contrib.auth`** |
| Адмінка | Flask-Admin | — | **`django.contrib.admin`** |
| WSGI / ASGI | WSGI | ASGI | обидва (`wsgi.py`, `asgi.py`) |
| Структура проєкту | будь-яка | будь-яка | **задана** (`startproject`) |

**Коли що брати.** FastAPI — чистий API для фронтенду/мобілки, максимум
швидкості й async. Flask — маленький сервіс, де хочеться повного
контролю. Django — сайт із користувачами, формами, адмінкою і базою, де
важливо стартувати швидко й не винаходити авторизацію.

**Аналогія з 1С.** Flask/FastAPI — це «чистий Python + бібліотеки», як
писати облік на голому SQL. Django — платформа 1С:Підприємство: є
метадані (моделі), конфігуратор (міграції), типові форми (адмінка),
користувачі й права (auth), і все це працює разом, бо зроблено однією
командою. Відмінність — Django відкритий, безкоштовний, і «конфігурація»
— це звичайні Python-файли під git.

---

## 2. Встановлення і перший проєкт

```bash
.\.venv-1\Scripts\Activate.ps1          # у новому терміналі VS Code venv не активований!
pip install django
python -m django --version              # 6.1.1
```

**Створити проєкт** (папка `Урок 10/практика`):

```bash
django-admin startproject mysite
# або, якщо django-admin не в PATH:
python -m django startproject mysite
```

Що з'явилось:

```
mysite/                 ← папка-контейнер, назва не важлива, можна перейменувати
├── manage.py           ← пульт керування проєктом
└── mysite/             ← Python-пакет проєкту, назва = ім'я в імпортах
    ├── __init__.py
    ├── settings.py     ← усі налаштування
    ├── urls.py         ← кореневий список маршрутів
    ├── asgi.py         ← вхід для ASGI-сервера (uvicorn)
    └── wsgi.py         ← вхід для WSGI-сервера (gunicorn / waitress)
```

**Важливо:** дві папки `mysite` — це різні речі. Зовнішня — просто тека,
внутрішня — пакет, на який посилаються `mysite.settings`, `mysite.urls`.
Перейменувати внутрішню — значить переписати всі ці рядки.

**Перевірити, що все зібралось:**

```bash
cd mysite
python manage.py check
# System check identified no issues (0 silenced).
```

**Запустити сервер розробки:**

```bash
python manage.py runserver 8010       # 8000 у нас зайнятий стороннім сервісом
# Starting development server at http://127.0.0.1:8010/
```

`runserver` — тільки для розробки: однопотоковий, автоперезавантаження
при зміні файлів, віддає статику сам. У бою — gunicorn/uvicorn через
`wsgi.py`/`asgi.py`, як у FastAPI.

---

## 3. `manage.py` і `django-admin`

`django-admin` — глобальна команда з пакета Django. `manage.py` — та
сама команда, але вона спочатку ставить змінну оточення
`DJANGO_SETTINGS_MODULE=mysite.settings`, тобто «знає», який проєкт
обслуговує (див. `manage.py`, рядок з `os.environ.setdefault`). Тому:
`django-admin startproject` — один раз, поза проєктом; усе інше —
`python manage.py ...` зсередини.

Команди, які знадобляться сьогодні:

| Команда | Що робить |
|---|---|
| `check` | перевірка налаштувань без запуску |
| `runserver [port]` | сервер розробки |
| `startapp name` | створити застосунок |
| `makemigrations [app]` | з моделей → файли міграцій |
| `migrate` | застосувати міграції до бази |
| `sqlmigrate app 0001` | показати SQL міграції, не виконуючи |
| `showmigrations` | список міграцій і що вже застосовано |
| `createsuperuser` | адміністратор для адмінки |
| `shell` | Python із завантаженим Django (як `python -i` + `django.setup()`) |
| `test` | запустити тести |
| `dbshell` | консоль бази (`sqlite3` / `psql`) |

У 1С це «Конфігуратор → Адміністрування» плюс «Оновити конфігурацію БД»,
але з командного рядка.

---

## 4. `settings.py` — один файл замість `db.py` + конфігів

Розбираємо згенерований файл згори донизу; повний — у
`практика/mysite/mysite/settings.py`.

```python
BASE_DIR = Path(__file__).resolve().parent.parent   # папка з manage.py
```

Усі шляхи будують від нього: `BASE_DIR / "db.sqlite3"`. Це `pathlib`, а
не рядки — можна ділити `/`.

```python
SECRET_KEY = 'django-insecure-...'   # підпис cookie/сесій/CSRF-токенів
DEBUG = True                         # докладні сторінки помилок; у бою False
ALLOWED_HOSTS = []                   # при DEBUG=False — список доменів
```

**Важливо:** `SECRET_KEY` у репозиторії — так робити не можна. Django
одразу пише в назві `insecure`. У бою — зі змінної оточення:
`os.environ["DJANGO_SECRET_KEY"]`.

```python
INSTALLED_APPS = [
    'django.contrib.admin',          # адмінка
    'django.contrib.auth',           # користувачі, групи, права
    'django.contrib.contenttypes',   # реєстр моделей (для прав і generic-зв'язків)
    'django.contrib.sessions',       # сесії (таблиця django_session)
    'django.contrib.messages',       # одноразові повідомлення «Збережено»
    'django.contrib.staticfiles',    # CSS/JS у розробці
    'blog',                          # ← наш застосунок, дописуємо самі
]
```

`INSTALLED_APPS` — головний реєстр. Те, чого тут немає, для Django не
існує: моделі не бачить `makemigrations`, шаблони — `render`, адмінка —
`admin.py`. **Найчастіша помилка новачка:** створив `startapp`, написав
модель, `makemigrations` каже `No changes detected` — бо застосунок не
доданий сюди.

```python
MIDDLEWARE = [...]       # ланцюжок обробників «до view» і «після view»
```

Кожен запит проходить список згори донизу, відповідь — знизу догори.
`SessionMiddleware` дістає сесію з cookie, `AuthenticationMiddleware`
кладе `request.user`, `CsrfViewMiddleware` перевіряє токен у POST-формах.
Це декоратори з уроку 6, тільки глобальні і впорядковані.

```python
ROOT_URLCONF = 'mysite.urls'          # з якого файла починати пошук маршруту
TEMPLATES = [{... 'APP_DIRS': True ...}]   # шукати шаблони в <app>/templates/
WSGI_APPLICATION = 'mysite.wsgi.application'
```

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}
```

Порівняй із уроком 9: там був URL `postgresql+psycopg://postgres:secret@
127.0.0.1:5432/shop_orm` і `create_engine`. Тут — словник, і Engine
Django створює сам. **SQLite за замовчуванням**, файл з'явиться після
першого `migrate`. Щоб перейти на наш PostgreSQL у Docker — замінити
словник (потрібен `psycopg`, він уже стоїть):

```python
'default': {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': 'shop_django',
    'USER': 'postgres',
    'PASSWORD': 'secret',
    'HOST': '127.0.0.1',
    'PORT': '5432',
}
```

Код моделей і запитів при цьому **не змінюється** — та сама обіцянка
ORM, що і в SQLAlchemy. Сьогодні лишаємось на SQLite: нуль налаштувань,
файл можна просто видалити й почати заново.

```python
LANGUAGE_CODE = 'uk'          # мова адмінки й повідомлень (ми змінили з en-us)
TIME_ZONE = 'Europe/Kyiv'     # ми змінили з UTC
USE_TZ = True                 # у базі — UTC, показ — у TIME_ZONE
STATIC_URL = 'static/'
```

`USE_TZ = True` означає: `created_at` у базі лежить як UTC
(`2026-09-15T16:19:45Z`), а шаблон показує київський час
(`19:19`). Це видно у нашому `/api/posts/` проти сторінки `/`.

`MAILERS` — новинка Django 6: у розробці листи «надсилаються» в консоль.

---

## 5. Проєкт і застосунки: `startapp`

**Проєкт** — це налаштування + кореневий `urls.py`. **Застосунок (app)**
— Python-пакет із моделями, view і шаблонами однієї предметної області.
Проєкт складається з кількох застосунків: `blog`, `shop`, `accounts`, а
`django.contrib.*` — теж застосунки, тільки чужі.

Аналогія з 1С: проєкт — конфігурація, застосунок — підсистема. У 1С
підсистема — це радше групування; у Django застосунок можна фізично
перенести в інший проєкт (`pip install django-allauth` — це чужий
застосунок).

```bash
python manage.py startapp blog
```

```
blog/
├── __init__.py
├── admin.py          ← реєстрація моделей в адмінці
├── apps.py           ← BlogConfig: ім'я застосунку
├── migrations/       ← сюди makemigrations складатиме файли
│   └── __init__.py
├── models.py         ← моделі
├── tests.py          ← тести
└── views.py          ← обробники запитів
```

Чого **немає** і що ми додали самі: `urls.py` (маршрути застосунку) і
`templates/blog/` (шаблони). Далі — `'blog'` в `INSTALLED_APPS`.

---

## 6. Маршрути: `urls.py` замість `@app.get`

У Flask/FastAPI маршрут — декоратор над функцією. У Django — **список**
`urlpatterns` в окремому файлі; view про свою адресу не знає.

Кореневий `mysite/urls.py`:

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('blog.urls')),     # усе, що не admin/, віддати в blog
]
```

`blog/urls.py` — наш:

```python
from django.urls import path

from . import views

app_name = "blog"                       # простір імен для {% url 'blog:...' %}

urlpatterns = [
    path("hello/", views.hello, name="hello"),
    path("", views.post_list, name="post_list"),
    path("posts/<int:pk>/", views.post_detail, name="post_detail"),
    path("api/posts/", views.post_list_json, name="post_list_json"),
]
```

- `<int:pk>` — конвертер: як `{item_id}` + анотація `int` у FastAPI.
  Є `str`, `int`, `slug`, `uuid`, `path`. Не збіглось — 404 ще до view.
- `name=` — ім'я маршруту. У шаблонах і коді пишемо `reverse("blog:
  post_detail", args=[3])` або `{% url 'blog:post_detail' post.pk %}`, а
  не `/posts/3/`. Зміниш адресу в одному місці — посилання не зламаються.
- `include()` — вкладеність: `blog/urls.py` нічого не знає про те, за
  якою адресою його підключили. Це `APIRouter` із FastAPI / Blueprint із
  Flask.
- **Слеш у кінці** — конвенція Django (`posts/3/`). `CommonMiddleware`
  за замовчуванням редиректить `posts/3` → `posts/3/` (`APPEND_SLASH`).

---

## 7. View — функція `request → response`

```python
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render


def hello(request: HttpRequest) -> HttpResponse:
    return HttpResponse("Привіт з Django!")
```

Той самий контракт, що у Flask: перший аргумент — завжди `request`,
результат — об'єкт відповіді. Відмінності від FastAPI:

- `request` передається **явно**, а не через `Depends`/глобальний контекст.
- Повернути рядок не можна — тільки `HttpResponse` або нащадок
  (`JsonResponse`, `HttpResponseRedirect`, результат `render()`).
- Параметри з URL (`pk`) приходять як іменовані аргументи функції.

```python
def post_detail(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk, is_published=True)
    return render(request, "blog/post_detail.html", {"post": post})
```

`get_object_or_404` — `Post.objects.get(...)`, але замість винятку
`DoesNotExist` — сторінка 404. У FastAPI ми писали `raise HTTPException
(404)` руками. Перевірено: `/posts/3/` (чернетка) → `404`.

`render(request, шаблон, контекст)` — знайти шаблон, підставити словник,
загорнути в `HttpResponse`. Це `render_template` із Flask.

```python
def post_list_json(request: HttpRequest) -> JsonResponse:
    posts = Post.objects.filter(is_published=True).values(
        "id", "title", "author__username", "created_at"
    )
    return JsonResponse(list(posts), safe=False)
```

`safe=False` — бо віддаємо список, а не словник (захист від старої
вразливості JSON-масивів). `author__username` — подвійне підкреслення
= «через зв'язок» (див. розділ 9). Це наш `/api/posts/`:

```json
[{"id": 2, "title": "Що таке MTV", "author__username": "admin",
  "created_at": "2026-09-15T16:19:45.542Z"}, ...]
```

Django вміє й **class-based views** (`ListView`, `DetailView`) — це
наступні уроки; сьогодні функції, бо вони прозорі.

---

## 8. Шаблони: DTL проти Jinja2

Django Template Language виглядає як Jinja2 з уроку 6 (Jinja2 і був
натхнений ним), але **не** Jinja2:

| | Jinja2 | DTL |
|---|---|---|
| Змінна | `{{ post.title }}` | так само |
| Тег | `{% for %}` … `{% endfor %}` | так само |
| Виклик методу | `{{ post.get_name() }}` | **`{{ post.get_name }}`** — без дужок, аргументи не можна |
| Фільтр | `{{ x\|upper }}` | так само, але свій набір |
| Порожній цикл | `{% else %}` у `for` | **`{% empty %}`** |
| Наслідування | `{% extends %}`, `{% block %}` | так само |
| Посилання | руками | **`{% url 'blog:post_detail' post.pk %}`** |
| Логіка | майже будь-яка | **навмисно бідна**: без арифметики, без викликів з аргументами |

Бідність DTL — ідея: логіка живе у view, шаблон лише показує. Кому мало
— підключають Jinja2 як другий бекенд у `TEMPLATES`.

**Де лежать шаблони.** `APP_DIRS: True` → у `<app>/templates/`. Але
**обов'язково з підпапкою імені застосунку**: `blog/templates/blog/
post_list.html`, а в коді — `"blog/post_list.html"`. Чому: Django
збирає теки `templates/` **усіх** застосунків в один простір; без
підпапки `base.html` з `blog` і `base.html` із `shop` зіткнуться, і
виграє той, чий застосунок вище в `INSTALLED_APPS`.

Наш `post_list.html`:

```django
{% extends "blog/base.html" %}

{% block content %}
<h1>Пости</h1>
{% for post in posts %}
    <h2><a href="{% url 'blog:post_detail' post.pk %}">{{ post.title }}</a></h2>
    <small>{{ post.author.username }} · {{ post.created_at|date:"d.m.Y H:i" }}</small>
{% empty %}
    <p>Постів поки немає.</p>
{% endfor %}
{% endblock %}
```

Автоекранування ввімкнене: `{{ post.title }}` із `<script>` виведе
`&lt;script&gt;`. Як і в Jinja2 у Flask.

---

## 9. Моделі: Django ORM після SQLAlchemy

```python
from django.conf import settings
from django.db import models


class Post(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title
```

Те саме, що `class Post(Base)` в уроці 9, але з іншими правилами:

| Урок 9 (SQLAlchemy) | Django | Відмінність |
|---|---|---|
| `class Post(Base)` + `__tablename__` | `class Post(models.Model)` | ім'я таблиці автоматично: `blog_post` (`<app>_<model>`) |
| `id: Mapped[int] = mapped_column(primary_key=True)` | нічого | `id` додається сам (`AutoField`) |
| `Mapped[str]` / `Mapped[str \| None]` | `CharField(max_length=...)`, `null=True` | тип — з класу поля, не з анотації |
| `String(200)` | `CharField(max_length=200)` | `max_length` **обов'язковий** |
| `author_id: ForeignKey` **+** `author: relationship` | **одне** поле `ForeignKey` | Django сам створює колонку `author_id` і атрибут `post.author` |
| `back_populates="posts"` | `related_name="posts"` | `user.posts` — менеджер, не список: `user.posts.all()` |
| `cascade="all, delete-orphan"` | `on_delete=models.CASCADE` | **обов'язковий** аргумент; каскад робить Django, а не база |
| `server_default=func.now()` | `auto_now_add=True` | ставить Python при першому `save()` |
| `Base.metadata.create_all()` | `makemigrations` + `migrate` | міграції вбудовані, `create_all` немає |
| `session.add(obj); session.commit()` | `obj.save()` або `Post.objects.create(...)` | **немає сесії**: кожен `save()` — окремий INSERT/UPDATE |
| `session.get(Post, 1)` | `Post.objects.get(pk=1)` | `DoesNotExist` замість `None` |
| `session.scalars(select(Post).where(...))` | `Post.objects.filter(...)` | QuerySet — лінивий, поки не ітерували |
| `selectinload(Post.author)` | `select_related("author")` (JOIN) / `prefetch_related` (два запити) | так само лікує N+1 |

**Дві речі, які здивують після SQLAlchemy:**

1. **Немає Session.** `post.title = "x"; post.save()` — і UPDATE уже в
   базі. Транзакція за замовчуванням — autocommit на кожен запит; щоб
   об'єднати кілька дій — `with transaction.atomic():`. У 1С це
   `Записать()` на об'єкті — тут так само, на об'єкті, а не на «столі».
2. **`blank` і `null` — різне.** `null=True` — база дозволяє `NULL`;
   `blank=True` — форма/адмінка дозволяє порожнє. Для рядків правило:
   `blank=True` без `null=True` (порожній рядок замість `NULL`), для
   чисел/дат — обидва.

**`settings.AUTH_USER_MODEL`** замість `from django.contrib.auth.models
import User` — щоб модель користувача можна було підмінити пізніше.
Модель `User` з іменем, паролем (хеш!), e-mail, `is_staff`,
`is_superuser`, групами й правами ми **не писали** — вона прийшла з
`django.contrib.auth`. В уроці 9 викладач писав `User` руками.

**Менеджер `objects` і QuerySet.** `Post.objects` — вхід до запитів;
`.filter()`, `.exclude()`, `.order_by()`, `.values()` повертають новий
QuerySet і **не йдуть у базу**. SQL летить при ітерації, `list()`,
`len()`, `.count()`, `.first()`, `.get()`. Подивитись SQL — `print(qs.
query)`; ми бачили в `shell`:

```sql
SELECT "blog_post"."id", "blog_post"."title", ... FROM "blog_post"
WHERE "blog_post"."is_published" = True ORDER BY "blog_post"."created_at" DESC
```

`ORDER BY` з'явився з `Meta.ordering`. Умови — через подвійне
підкреслення: `title__icontains="django"`, `created_at__year=2026`,
`author__username="admin"`. Це замість `Post.title.ilike(...)` із
SQLAlchemy.

---

## 10. Міграції — Alembic, який завжди з тобою

```bash
python manage.py makemigrations
# Migrations for 'blog':
#   blog\migrations\0001_initial.py
#     + Create model Post
```

Django порівняв моделі з **попередніми міграціями** (не з базою!) і
написав `0001_initial.py` — Python-файл з операціями `CreateModel`,
`AddField`… Це `alembic revision --autogenerate`, тільки без `env.py`
і `target_metadata`: Django знає свої моделі з `INSTALLED_APPS`.

```bash
python manage.py sqlmigrate blog 0001
```

```sql
CREATE TABLE "blog_post" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "title" varchar(200) NOT NULL,
    "body" text NOT NULL,
    "created_at" datetime NOT NULL,
    "is_published" bool NOT NULL,
    "author_id" integer NOT NULL REFERENCES "auth_user" ("id")
        DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX "blog_post_author_id_dd7a8485" ON "blog_post" ("author_id");
```

Зверни увагу: **індекс на зовнішній ключ Django створив сам** — в уроці 8
ми пам'ятали, що PostgreSQL цього не робить, і писали `CREATE INDEX`
руками. `DEFERRABLE INITIALLY DEFERRED` — перевірка FK наприкінці
транзакції.

```bash
python manage.py migrate
# Applying contenttypes.0001_initial... OK
# Applying auth.0001_initial... OK
# ...
# Applying blog.0001_initial... OK
# Applying sessions.0001_initial... OK
```

18 міграцій — і 11 таблиць у `db.sqlite3`:

```
auth_group, auth_group_permissions, auth_permission, auth_user,
auth_user_groups, auth_user_user_permissions,   ← користувачі, групи, права
blog_post,                                       ← наша
django_admin_log,                                ← журнал дій в адмінці
django_content_type,                             ← реєстр моделей
django_migrations,                               ← що вже застосовано (= alembic_version)
django_session                                   ← сесії
```

Порядок: `contenttypes` → `auth` → `blog`, бо `blog_post` посилається на
`auth_user`. Залежності записані в самих міграціях (`dependencies = [...]`).

**Цикл змін схеми** (те, за що в уроці 9 відповідав Alembic):

```
змінив models.py → makemigrations → (подивився sqlmigrate) → migrate → git add migrations/
```

**Важливо:**
- Файли `migrations/*.py` — під git. Колега робить `git pull` →
  `migrate`. Без них у нього база не побудується.
- `migrate` записує в `django_migrations`, що застосовано. Видалив файл
  міграції, а запис лишився — Django «зависне» між станами. Не видаляти
  застосовані міграції.
- Додаєш `NOT NULL`-поле в таблицю з рядками — `makemigrations` спитає
  значення за замовчуванням для наявних рядків. Це та сама проблема
  `ALTER TABLE ADD COLUMN NOT NULL`, що в уроці 9.
- `--fake` — позначити міграцію застосованою, не виконуючи. Рятує, коли
  таблиці вже є (перехід зі старої бази), але легко вистрелити в ногу.

---

## 11. Адмінка — типова форма з коробки

```bash
python manage.py createsuperuser        # інтерактивно: ім'я, e-mail, пароль
# у практиці — seed.py створює admin / secret без питань
```

`blog/admin.py`:

```python
from django.contrib import admin

from .models import Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "created_at", "is_published")
    list_filter = ("is_published", "author")
    search_fields = ("title", "body")
```

`http://127.0.0.1:8010/admin/` → вхід `admin` / `secret` → CRUD над
`Post` і `User` з пошуком, фільтрами, журналом змін. Це те, для чого в
уроках 7–9 ми відкривали `/docs` і pgAdmin, — але для людини, з правами
і без SQL. У 1С — типова форма списку й форма елемента, які платформа
малює з метаданих. `__str__` моделі — це «Представлення» об'єкта: без
нього в адмінці буде `Post object (1)`.

Без `@admin.register` модель в адмінці **не з'являється** — реєстрація
явна, як і в `INSTALLED_APPS`.

---

## 12. Тести і `shell`

**`python manage.py shell`** — REPL із `django.setup()`; Django 6 сам
імпортує моделі (`13 objects imported automatically`). Наш прогін:

```python
>>> from blog.models import Post
>>> qs = Post.objects.filter(is_published=True)
>>> print(qs.query)            # SQL, який піде в базу
>>> list(qs)                   # [<Post: Що таке MTV>, <Post: Привіт, Django>]
>>> p = Post.objects.get(pk=1)
>>> p.author.username, p.author.posts.count()     # ('admin', 3)
```

`p.author` — окремий SELECT (lazy, як в уроці 9); `p.author.posts.
count()` — ще один `SELECT COUNT(*)`.

**Тести** — `blog/tests.py`, `TestCase` з `unittest`, плюс:

- Django створює **окрему тимчасову базу** (`test_...`), проганяє
  міграції, після тестів видаляє. Робоча `db.sqlite3` не чіпається.
- Кожен тест — у транзакції з відкатом: `setUp` створює користувача і два
  пости, і вони не «протікають» між тестами.
- `self.client` — тестовий HTTP-клієнт, як `TestClient` у FastAPI:
  `self.client.get(reverse("blog:post_list"))`.
- `assertContains` / `assertNotContains` — перевірка і статусу 200, і
  тексту в відповіді.

```bash
python manage.py test
# Found 4 test(s).
# Ran 4 tests in 1.743s
# OK
```

---

## 13. Життєвий цикл запиту (MTV)

Django називає свою архітектуру **MTV**: Model — Template — View. Це MVC
з уроку 6, але «View» тут — це контролер, а роль «view» із MVC грає
Template. Термінологія плутана, суть та сама.

```
браузер GET /posts/1/
  → wsgi.py / runserver
  → MIDDLEWARE згори донизу (сесія, request.user, CSRF …)
  → ROOT_URLCONF: mysite/urls.py → include → blog/urls.py
      path("posts/<int:pk>/") збігся → views.post_detail(request, pk=1)
  → view: get_object_or_404(Post, pk=1)          ← Model, ORM → SQL → SQLite
  → render("blog/post_detail.html", {...})       ← Template
  → HttpResponse
  → MIDDLEWARE знизу догори
  → браузер
```

У логах `runserver` це один рядок:
`"GET /posts/1/ HTTP/1.1" 200 794`.

---

## 14. Часті помилки

| Симптом | Причина |
|---|---|
| `No changes detected` після `makemigrations` | застосунок не в `INSTALLED_APPS` |
| `TemplateDoesNotExist blog/post_list.html` | шаблон не в `<app>/templates/<app>/`, або застосунок не в `INSTALLED_APPS` |
| `NoReverseMatch` | ім'я маршруту з помилкою, або забув `app_name`/префікс `blog:` |
| `no such table: blog_post` | не зробив `migrate` |
| `'django-admin' is not recognized` | venv не активований → `python -m django` |
| Помилка `CSRF verification failed` у POST-формі | немає `{% csrf_token %}` у формі |
| `ImproperlyConfigured: settings are not configured` | запускаєш Python-скрипт поза `manage.py` без `DJANGO_SETTINGS_MODULE` + `django.setup()` (див. `seed.py`) |
| `Post object (1)` в адмінці | нема `__str__` |
| Порт 8000 відповідає `{"detail":"Not Found"}` | наш сторонній сервіс; запускати `runserver 8010` |
| `IntegrityError: NOT NULL constraint failed: blog_post.author_id` | створюєш пост без `author=` — FK обов'язковий, як `NOT NULL` в уроці 8 |

---

## 15. Шпаргалка

```bash
# Проєкт
pip install django
django-admin startproject mysite ; cd mysite
python manage.py startapp blog          # + 'blog' в INSTALLED_APPS
python manage.py runserver 8010

# Схема
python manage.py makemigrations
python manage.py sqlmigrate blog 0001
python manage.py migrate
python manage.py showmigrations

# Дані
python manage.py createsuperuser
python manage.py shell
python manage.py test
```

```python
# Модель
class Post(models.Model):
    title = models.CharField(max_length=200)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

# CRUD
Post.objects.create(title="x", author=user)
Post.objects.get(pk=1)                       # DoesNotExist, якщо немає
Post.objects.filter(is_published=True).order_by("-created_at")
post.title = "y"; post.save()
post.delete()

# Маршрут + view + шаблон
path("posts/<int:pk>/", views.post_detail, name="post_detail")
def post_detail(request, pk): return render(request, "blog/post_detail.html", {"post": get_object_or_404(Post, pk=pk)})
{% url 'blog:post_detail' post.pk %}
```

---

## 16. Словник: 1С → Django (і що з уроку 9 як називається тут)

| У 1С | В уроці 9 (SQLAlchemy) | У Django |
|---|---|---|
| Конфігурація | проєкт `bookshop/` | проєкт (`settings.py` + `urls.py`) |
| Підсистема | — | застосунок (`startapp`) |
| Об'єкт метаданих | `class Book(Base)` | `class Post(models.Model)` |
| Реквізит | `Mapped[...] = mapped_column()` | `models.CharField(...)` |
| Реквізит-посилання | `ForeignKey` + `relationship` | `models.ForeignKey(...)` — одне поле |
| `Записать()` | `session.add()` + `commit()` | `obj.save()` |
| Запит | `select(Book).where()` | `Post.objects.filter()` |
| «Оновити конфігурацію БД» | Alembic | `makemigrations` + `migrate` |
| Типова форма списку / елемента | — (`/docs`, pgAdmin) | адмінка |
| Користувачі, ролі, права | — | `django.contrib.auth` |
| Обробник команди / HTTP-сервіс | `@app.get` | `path()` + view |
| Макет | Jinja2 (Flask) | шаблон DTL |
| Представлення об'єкта | — | `__str__` |

---

## 17. Другий проєкт: Django + Jinja2 (`практика/jinja_site`)

DTL — не єдиний варіант. Django має вбудований бекенд для Jinja2 —
того самого, що ми знаємо з Flask (урок 6). Створюємо другий проєкт:

```bash
django-admin startproject jinja_site ; cd jinja_site
python manage.py startapp blog       # + 'blog' в INSTALLED_APPS
```

### `settings.py`: два бекенди в `TEMPLATES`

```python
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.jinja2.Jinja2',
        'DIRS': [BASE_DIR / 'jinja2'],
        'APP_DIRS': True,                       # шукає в <app>/jinja2/
        'OPTIONS': {
            'environment': 'jinja_site.jinja2.environment',
        },
    },
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'APP_DIRS': True,                       # шукає в <app>/templates/
        ...
    },
]
```

`render()` у view **не змінюється**. Django йде по списку: спочатку
Jinja2 шукає `blog/post_list.html` у теках `jinja2/`, не знайшов — DTL
шукає в `templates/`. Тому:

- наші шаблони лежать у **`blog/jinja2/blog/`** (не `templates/`);
- DTL **лишаємо другим** — адмінка вміє малювати себе тільки на DTL.
  Перевірено: `/admin/login/` → 200, хоча Jinja2 стоїть першим.

### `jinja_site/jinja2.py`: оточення

Jinja2 нічого не знає про Django: у ньому немає тегів `{% url %}` і
`{% static %}`. Замість тегів — **функції**, і їх треба покласти в
`Environment` самому:

```python
from django.templatetags.static import static
from django.urls import reverse
from jinja2 import Environment


def environment(**options) -> Environment:
    env = Environment(**options)
    env.globals.update(static=static, url=reverse)
    return env
```

`**options` — те, що Django передає сам: `loader`, `autoescape=True`,
`auto_reload` при `DEBUG`, `undefined`. Не забути прокинути їх, інакше
шаблони не знайдуться.

Контекст Jinja2-бекенд теж кладе сам: `request`, `csrf_input`,
`csrf_token`. `context_processors` для нього не потрібні (є, але
не рекомендуються).

### Той самий шаблон у двох мовах

| Що | DTL (`mysite`) | Jinja2 (`jinja_site`) |
|---|---|---|
| Посилання | `{% url 'blog:post_detail' post.pk %}` | `{{ url('blog:post_detail', args=[post.pk]) }}` |
| Дата | `{{ post.created_at\|date:"d.m.Y H:i" }}` | `{{ post.created_at.strftime('%d.%m.%Y %H:%M') }}` |
| Метод з логікою | не можна з аргументами | `{{ post.word_count() }}` — звичайний виклик |
| Кількість | `{{ posts.count }}` (SQL `COUNT`) | `{{ posts\|length }}` (рахує Python) |
| Порожній цикл | `{% empty %}` | `{% else %}` у `for` |
| Лічильник | `{{ forloop.counter }}` | `{{ loop.index }}`, `loop.length` |
| Умова у циклі | `{% if %}` всередині | `{% for p in ... if p.strip() %}` |
| Абзаци | `{{ post.body\|linebreaks }}` | `post.body.split('\n')` + цикл |
| Користувач | `{{ user.username }}` (context processor) | `{{ request.user.username }}` |
| CSRF у формі | `{% csrf_token %}` | `{{ csrf_input }}` |
| Коментар | `{# #}` | `{# #}` |

Прогін: `/` показує «Пости (2)», «5 сл.», «№1 з 2» — усе це Python,
викликаний із шаблону, чого DTL не дозволяє.

**Важливо про тести:** `response.templates` для Jinja2 **порожній** —
сигнал `template_rendered`, на якому тримається `assertTemplateUsed`,
шле тільки DTL. Перевіряти треба вміст відповіді (`assertContains`).

### Що обрати

- **DTL** — за замовчуванням, з ним працюють адмінка, сторонні
  застосунки, вся документація й `{% csrf_token %}`. Логіка — у view.
- **Jinja2** — коли вже знаєш його з Flask, потрібна швидкість
  (компілюється в Python) або логіка в шаблоні. Але два бекенди в
  одному проєкті — це дві мови шаблонів, які плутаються; сторонні
  застосунки все одно принесуть DTL.

Для курсу — DTL; `jinja_site` — щоб побачити, що Django не зациклений на
своєму, і як «бекенд шаблонів» відрізняється від «фреймворку».

---

## 18. Проєкт за викладачем: `практика/DjangoProject`

Викладач створює проєкт майстром PyCharm («New Project → Django»), тому
структура трохи інша, ніж у `startproject`: `.venv` всередині проєкту і
папка **`templates/`** у корені, прописана в `DIRS`. Порядок дій на
занятті — і що за кожним стоїть.

### 18.1. Порожній проєкт

```bash
django-admin startproject DjangoProject      # у викладача — DjangoProject2
cd DjangoProject
python manage.py runserver 8012              # http://127.0.0.1:8012/ → «The install worked successfully!»
```

Дві папки `DjangoProject` — **корінь** (паркан: `manage.py`, venv,
застосунки; можна перейменувати) і **пакет** (дім: `settings.py`,
`urls.py`; на нього посилаються `DjangoProject.settings`,
`DjangoProject.urls`, `DjangoProject.wsgi.application` — перейменування
= правка всіх цих рядків). Уникнути дубля: `startproject DjangoProject .`
(з крапкою) або перейменувати пакет у `config`.

Після першого `runserver` з'являються `__pycache__/` (байткод, у git не
йде) і **порожній `db.sqlite3` на 0 байт** — SQLite створює файл при
першому підключенні, таблиці з'являться після `migrate`. Попередження
«18 unapplied migrations» — не помилка: сайт працює, впаде лише `/admin/`.

### 18.2. `settings.py` і `urls.py` — по рядках

Розібрано в розділах 4 і 6; на занятті окремо зупинялись на:

| Налаштування | Одним реченням | 1С |
|---|---|---|
| `INSTALLED_APPS` | реєстр застосунків; чого тут немає — для Django не існує (`No changes detected`) | дерево конфігурації |
| `MIDDLEWARE` | конвеєр «до view / після view», згори донизу і назад; порядок важливий (`Auth` після `Session`) | загальні підписки на події |
| `ROOT_URLCONF` | з якого модуля починати пошук маршруту (`'DjangoProject.urls'`) | модуль, з якого стартує розбір адреси |
| `WSGI_APPLICATION` | об'єкт `application` з `wsgi.py`, який викликає сервер | точка входу для веб-сервера |
| `DATABASES` | словник підключень, `'default'` обов'язковий; `ENGINE` = діалект з уроку 9 | параметри інформаційної бази |
| `AUTH_PASSWORD_VALIDATORS` | правила для нового пароля (довжина, схожість на логін, словник, не тільки цифри); зберігається **хеш** `pbkdf2_sha256$…` | налаштування складності паролів |
| `STATIC_URL` | префікс адреси для CSS/JS (`/static/…`); при `DEBUG=False` статику роздає nginx/Apache після `collectstatic` | макети й картинки конфігурації |
| `DEFAULT_AUTO_FIELD` | у Django 6 **немає** — `BigAutoField` став умовчанням; у викладача (Django < 6) рядок є, результат той самий | — |

**Секрети** — не в `settings.py`, а в `.env` (`python-dotenv` уже є) +
`os.environ['DJANGO_SECRET_KEY']`; `.env` у `.gitignore`.

### 18.3. Застосунок, два `urls.py`, view

```bash
python manage.py startapp my_app             # + 'my_app' в INSTALLED_APPS!
```

`my_app/urls.py` `startapp` **не створює** — пишемо самі. Стиль
викладача — імпорт самих функцій:

```python
# my_app/urls.py
from django.urls import path
from .views import test_view, test_view_2

urlpatterns = [
    path('', test_view, name='test_view'),
    path('view/', test_view_2, name='test_view_2'),
]

# DjangoProject/urls.py
urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('my_app.urls')),        # усе, що не admin/ → my_app
]
```

`include` відрізає збіглий префікс і віддає решту вкладеному списку.
Кожна нова сторінка = функція у `views.py` + рядок `path()` — кореневий
файл більше не чіпаємо. `views.test_view` **без дужок** — передаємо
функцію, Django викличе її сам.

**301 на `/view` → `/view/`**: `CommonMiddleware` з `APPEND_SLASH=True`
додає слеш (тільки додає, не прибирає); 301 = «назавжди», браузер
кешує — після зміни маршруту на `'view'` без слеша старий редирект ще
живе в кеші. POST без слеша при `DEBUG=True` падає з `RuntimeError`
навмисно. Правило: слеш у `path()` — завжди в кінці, ніколи на початку.

### 18.4. Шаблон

`templates/index.html` у корені (`DIRS`), у view — `render`:

```python
def test_view_2(request):
    context = {"title": "Перша сторінка", "items": ["Model", "Template", "View"]}
    return render(request, "index.html", context)     # не "templates/index.html"!
```

`render` = `render_to_string` + `HttpResponse`; ключі словника →
змінні шаблону. Це буква **T** в MTV (Django-«view» — це контролер
з MVC, а роль «view» грає шаблон).

### 18.5. Моделі, міграції, дані

```python
class Student(models.Model):
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    email = models.EmailField(unique=True)
    age = models.PositiveIntegerField()
    enrolled_at = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)        # додано другою міграцією

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Product(models.Model):                             # самостійне завдання
    name = models.CharField(max_length=100)
    price = models.IntegerField()
    description = models.TextField()

    def __str__(self):
        return self.name
```

Що згенерувало `sqlmigrate`: `EmailField` → `varchar(254) UNIQUE`
(формат перевіряють лише форми, база — тільки унікальність);
`PositiveIntegerField` → `integer unsigned CHECK ("age" >= 0`) —
`CHECK` з уроку 8 Django написав сам; усе `NOT NULL`, поки не сказано
`null=True`.

Цикл: **`makemigrations` → `sqlmigrate` (подивитись) → `migrate`**.
Три стани, які Django звіряє: `models.py` ↔ `migrations/*.py`
(`makemigrations`) ↔ таблиця `django_migrations` (`migrate`,
`showmigrations` показує `[X]`/`[ ]`).

Прогнано вживу:
- `0002_student_is_active` — `AddField`. На SQLite це не `ALTER TABLE`,
  а `CREATE new__… → INSERT … SELECT … , 1 → DROP → RENAME`, бо SQLite
  не вміє додавати колонку з обмеженнями. `migrate my_app 0001` відкотив
  (`Unapplying … OK`), `migrate my_app` повернув.
- Нове `NOT NULL`-поле без `default` у таблиці з рядками →
  `makemigrations` **зупиняється і питає** значення для наявних рядків.
  Вихід: `default=…`, одноразове значення, або (тільки поки міграцію
  ніхто не застосував) відкотити й перегенерувати.
- Застосовані міграції не видаляти і не редагувати — у колег
  `django_migrations` уже їх пам'ятає.

`shell` (`python manage.py shell`, моделі імпортуються самі):
`Student.objects.create(...)` — INSERT одразу, без сесії;
`.filter(age__gte=18)`; дубль `email` → `IntegrityError: UNIQUE
constraint failed` без потреби в `rollback()`.

### 18.6. Суперкористувач і адмінка

```bash
python manage.py createsuperuser                 # інтерактивно; короткий пароль → «Bypass? y»
DJANGO_SUPERUSER_PASSWORD=secret python manage.py createsuperuser --noinput --username admin --email …
python manage.py changepassword admin
```

У `auth_user`: `is_staff` (може зайти в адмінку), `is_superuser` (усі
права), `password = pbkdf2_sha256$1500000$сіль$хеш` —
`check_password('secret')` хешує введене і порівнює.

```python
# my_app/admin.py
from .models import Product, Student
admin.site.register(Student)
admin.site.register(Product)
```

`/admin/my_app/student/` — список, `add/`, пошук за `__str__`. Без
`register` моделі в адмінці немає. Для налаштування колонок —
`@admin.register(Student)` + `class StudentAdmin(admin.ModelAdmin)` з
`list_display`, `list_filter`, `search_fields`.

### 18.7. Подивитись `db.sqlite3`

Адмінка; `manage.py shell`; розширення VS Code **SQLite3 Editor**
(`yy0931.vscode-sqlite3-editor`, поставлено 15 вересня 2026 — клік по
файлу відкриває таблиці, є поле для SQL); у PyCharm Pro — вкладка
Database. `manage.py dbshell` не працює: немає `sqlite3.exe`.

### 18.8. Ловушка заняття: «Page not found /admin/my_app/student/»

Сторінка 404 при `DEBUG=True` перелічує всі маршрути, які знає
**працюючий процес**. У списку були `admin/auth/user/`, але не
`admin/my_app/…` → сервер стартував до `register(Student)` і не
перечитав файл. Причина — мій тестовий `runserver --noreload`, який
лишився висіти на 8012. Звичайний `runserver` перечитує `.py` сам;
`--noreload` — ні. Діагноз: `netstat -ano | findstr :8012` → PID →
чий процес.

---

## 19. Місток до уроку 11

Сьогодні всі дані ми вводили через адмінку і `seed.py`. Наступний крок —
**форми**: `django.forms.Form` і `ModelForm`, які будують HTML-форму з
моделі, валідують POST (`{% csrf_token %}`, `form.is_valid()`,
`form.save()`) і показують помилки — це роль Pydantic з уроку 7, але для
HTML, а не JSON. Далі — class-based views (`ListView`, `CreateView`),
`django.contrib.auth` для входу/виходу, і переїзд `DATABASES` на
PostgreSQL у Docker.
