# Урок 16 — Авторизація та безпека в Django

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 15 — темплейтінг і контекст

### 0.1. Шаблон одним абзацом

**Шаблон** — HTML з «дірками», які Django заповнює даними з
**контексту** (словника, що передає view). Шаблон нічого не рахує і не
ходить у базу: він тільки **показує** те, що йому поклали на тацю.

```python
return render(request, "about.html", {"name": "Ігор", "skills": [...]})
#              запит    який шаблон    контекст — словник
```

Пуста або відсутня змінна **мовчки** стає `""` (помилки не буде), а все
з `{{ }}` **автоматично екранується** (`<script>` → `&lt;script&gt;`).
Друге — це вже **безпека**, до неї повернемося в цьому уроці.

### 0.2. Три види дужок

| Дужки | Що робить | Приклад |
|---|---|---|
| `{{ … }}` | **вивести** значення | `{{ article.title }}`, `{{ price\|floatformat:2 }}` |
| `{% … %}` | **зробити** дію (тег) | `{% for %}…{% endfor %}`, `{% if %}`, `{% extends %}`, `{% csrf_token %}` |
| `{# … #}` | коментар, у HTML не потрапить | `{# TODO #}` |

Парні теги закриваються `end…`: `{% endfor %}`, `{% endblock %}`,
`{% endif %}`.

### 0.3. Батьківський і дочірні шаблони

```django
{# base.html — каркас #}
{% load static %}
<link rel="stylesheet" href="{% static 'css/style.css' %}">
<title>{% block title %}Мій сайт{% endblock %}</title>
{% block content %}{% endblock %}
<footer>© {{ current_year }} {{ SITE_NAME }}</footer>
```

```django
{# about.html — дитина #}
{% extends 'base.html' %}
{% block title %}Про мене{% endblock %}
{% block content %}<h1>{{ name }}</h1>{% endblock %}
```

- `{% extends %}` — **першим** рядком, один на шаблон.
- Дитина заповнює лише **блоки**; текст поза блоками мовчки зникає.
- `{% include %}` — вставити шматок (наприклад, блок повідомлень), а не
  успадкувати каркас.

### 0.4. Фільтри — `|`

| Фільтр | Що дає | Пастка |
|---|---|---|
| `date:"d.m.Y"` | `14.09.2026` | місяць словом — `E`, а не `F`; у `date` немає `H:i` |
| `length` | кількість елементів / символів | `length_is` видалено в 5.1 |
| `truncatechars:60` | обрізати з `…` | `…` входить у 60 |
| `upper`, `default:"—"` | регістр, заміна порожнього | — |
| `safe` | **вимкнути** екранування | тільки для свого HTML, ніколи для введеного користувачем |

### 0.5. Свої теги й фільтри — `templatetags/`

```python
# my_app/templatetags/blog_extras.py
register = template.Library()

@register.filter                       # {{ text|cut_words:5 }}
@register.simple_tag                   # {% total_articles_count %}
@register.inclusion_tag("my_app/components/latest.html")  # свій шаблончик
```

У шаблоні — `{% load blog_extras %}`. Нова бібліотека підхоплюється
тільки після **перезапуску** сервера.

### 0.6. Статика і context processors

- `STATIC_URL = "static/"` + `STATICFILES_DIRS = [BASE_DIR / "static"]`,
  у шаблоні `{% load static %}` → `{% static 'css/style.css' %}`.
- **Context processor** — функція `(request) -> dict`, яку Django кличе
  на **кожен** рендер і домішує результат у контекст. Наші:
  `current_year`, `site_settings` (`SITE_NAME`). Реєструються в
  `TEMPLATES[0]["OPTIONS"]["context_processors"]`.
- Працює лише з `render()`/CBV (там є `request`), а не з голим
  `Template.render()`.

### 0.7. Що зробили на занятті

| Що | Де в `DjangoProject2` |
|---|---|
| каркас | `templates/base.html` |
| завдання 1 | `about.html` + `about_view`, `/about/` |
| завдання 2 | `catalog.html` + `catalog_view`, `/catalog/` — картки, `upper`, `truncatechars`, `date`, `if/else` |
| свої теги | `my_tags.py`, `blog_extras.py` |
| context processors | `current_year`, `site_settings` |

### 0.7a. Цикл `for` — як передати список у шаблон

**Крок 1. View кладе список у контекст** — під ключем, на який
посилатиметься шаблон:

```python
def about_view(request: HttpRequest) -> HttpResponse:
    context = {
        "name": "Ігор Мірошниченко",
        "skills": ["Python", "Django", "SQL"],   # ключ "skills" — ім'я в шаблоні
    }
    return render(request, "about.html", context)
```

У CBV те саме робить `ListView`: кладе `object_list` і
`<модель>_list` (або ім'я з `context_object_name`).

**Крок 2. Шаблон перебирає його тегом `{% for %}`:**

```django
<ul>
    {% for skill in skills %}       {# skill — нова змінна, skills — ключ з контексту #}
        <li>{{ skill }}</li>
    {% empty %}                     {# якщо список порожній або його немає #}
        <li>Навичок ще немає</li>
    {% endfor %}
</ul>
```

Дужки: `{% for %}` — **дія**, `{{ skill }}` — **вивести**. Закривати
обов'язково `{% endfor %}`.

**Перевірено прогоном (Django 6.1.1):**

| Шаблон | Контекст | Результат |
|---|---|---|
| `{% for s in skills %}{{ forloop.counter }}.{{ s }}{% if not forloop.last %}, {% endif %}{% endfor %}` | `['Python','Django','SQL']` | `1.Python, 2.Django, 3.SQL` |
| `… {% empty %}пусто{% endfor %}` | `[]` | `пусто` |
| `{% for k, v in d.items %}{{ k }}={{ v }};{% endfor %}` | `{'a': 1, 'b': 2}` | `a=1;b=2;` |
| `{% for s in skills reversed %}` | `['a','b','c']` | `cba` |
| `{% for p in ps %}{{ p.title }} {{ p.price }}` | список словників | `Ноут 10` (крапка = ключ словника) |
| `{% for x in items %}` | ключа `items` немає | `''` — **мовчки**, без помилки |
| `{% for x in 5 %}` | — | `TypeError: 'int' object is not iterable` |
| `{% for x in range(3) %}` | — | `TemplateSyntaxError`: виклики з дужками заборонені |
| `{% break %}` усередині | — | `TemplateSyntaxError: Invalid block tag 'break'` |
| `{% for s in "abc" %}` | — | `a-b-c-` (рядок перебирається по літерах) |

**Змінна `forloop`** — Django створює її сам усередині циклу:

| | Що дає |
|---|---|
| `forloop.counter` | номер з 1 |
| `forloop.counter0` | номер з 0 |
| `forloop.revcounter` | скільки лишилося (до 1) |
| `forloop.first` / `forloop.last` | `True` на першому / останньому |
| `forloop.parentloop` | `forloop` зовнішнього циклу (вкладені `for`) |

**Пастки:**

- **Ключ у контексті і ім'я в `for` мають збігатися**: у view `"skills"`,
  у шаблоні `skills`. Друкарська помилка → порожньо, **без помилки**
  (останній випадок у таблиці). Рятує `{% empty %}`: видно, що список
  не дійшов.
- **Немає `range`, `break`, `continue`.** Потрібно «перші 5» —
  `{% for a in articles|slice:":5" %}`, а краще обрізати у view
  (`[:5]`). Потрібна умова — фільтрувати у view (`filter()`), а не
  в шаблоні.
- **Словник з ключем `items`** ламає `d.items`: шаблон спершу шукає
  **ключ**, потім метод. `{'items': [1, 2]}` → `d.items` дасть `[1, 2]`,
  а не пари (перевірено: вивело `12`).
- `QuerySet` у `for` — запит у базу на першій ітерації. Звертання до
  `article.author.username` в циклі — **N+1** (урок 11): у view
  `select_related("author")`.

### 0.7b. Теги — що треба знати

**Тег** — `{% … %}`, команда шаблонізатору «зроби дію». Фільтр `|`
лише **змінює значення**, тег може робити все: цикл, умову, вставку
іншого шаблону, обчислення URL.

**Три правила:**

1. **Парні теги закриваються**: `for`→`endfor`, `if`→`endif`,
   `block`→`endblock`, `with`→`endwith`. Одиночні — без `end`: `url`,
   `static`, `csrf_token`, `include`, `extends`, `now`, `load`.
2. **Не вбудований тег треба `{% load %}`** у **кожному** шаблоні, де він
   потрібен. `load` у `base.html` дитині не передається.
3. **У тегах немає Python**: ні дужок, ні викликів з аргументами, ні
   `range`, ні `break`. Складне — у view або в свій тег.

**Вбудовані теги — перевірено прогоном (Django 6.1.1, `DjangoProject2`):**

| Тег | Приклад | Результат |
|---|---|---|
| `for` / `empty` | розділ 0.7a | — |
| `if` / `elif` / `else` | `{% if a == 1 %}1{% elif a == 2 %}2{% else %}?{% endif %}`, `a=2` | `2` |
| `if` з `and`, `>` | `{% if a > 1 and b %}` | `yes` |
| `if … in` | `{% if "Django" in skills %}` | `є` |
| `if` з дужками | `{% if (a > 1) %}` | **`TemplateSyntaxError`** — дужок у DTL немає |
| `url` | `{% url "about" %}` | `/about/` |
| `url` з параметром | `{% url "article_detail" 5 %}` або `pk=5` | `/articles/5/` |
| `url` з помилкою в імені | `{% url "nope" %}` | **`NoReverseMatch`** — сторінка падає |
| `with` | `{% with total=items\|length %}{{ total }}{% endwith %}` | `3` |
| `cycle` | `{% for … %}{% cycle "odd" "even" %}` | `odd even odd` (смужки таблиці) |
| `firstof` | `{% firstof a b "нема" %}`, `a=''`, `b=None` | `нема` |
| `now` | `{% now "Y" %}` | `2026` |
| `autoescape off` | `{% autoescape off %}{{ h }}{% endautoescape %}` | `<b>x</b>` (без нього `&lt;b&gt;…`) |
| `verbatim` | `{% verbatim %}{{ x }}{% endverbatim %}` | `{{ x }}` як текст (для Vue/JS) |
| `comment` | `{% comment %}…{% endcomment %}` | нічого (багаторядковий коментар) |
| `static` без `load` | `{% static "css/style.css" %}` | **`TemplateSyntaxError: Invalid block tag 'static'`** |
| свій тег без `load` | `{% total_articles_count %}` | те саме; з `{% load blog_extras %}` → `1` |
| `querystring` (з 5.1) | `{% querystring page=3 %}` на `/?page=2&q=py` | `?page=3&q=py` — решта параметрів зберігається |
| `csrf_token` | у `render(request, …)` | `<input type="hidden" name="csrfmiddlewaretoken" …>` |
| `csrf_token` без `request` | `Template.render({})` | **`''`** + `UserWarning` — тег мовчки порожній, POST отримає 403 |
| структура | `extends`, `block`, `include` | розділ 0.3 |

**Свої теги** (урок 15, розділ 9) — у `app/templatetags/*.py`:

| Декоратор | Що повертає | Виклик |
|---|---|---|
| `@register.filter` | змінене значення | `{{ text\|cut_words:5 }}` |
| `@register.simple_tag` | рядок/значення | `{% total_articles_count %}`, `{% tag as var %}` |
| `@register.inclusion_tag("шаблон")` | словник для свого шаблончика | `{% show_latest_articles 3 %}` |

**Пастки:**

- **Помилка в імені тега** → `TemplateSyntaxError`, сторінка не
  відкриється (на відміну від змінної — та мовчки порожня).
- **`{% url %}` з неіснуючим `name`** → `NoReverseMatch`. Хардкод
  `href="/articles/5/"` працює, але зламається при зміні `urls.py`.
- **`csrf_token` працює лише з `request`** у контексті (`render()` або
  CBV). Зі `Template.render()` — порожньо, і про це лише попередження.
  Для уроку 16 це важливо: без токена форма входу дасть 403.
- `{% autoescape off %}` і `|safe` — **вимикають захист від XSS**.
  Тільки для свого HTML.
- Новий файл у `templatetags/` видно лише після **перезапуску**
  сервера.

**Теги, які знадобляться в уроці 16:**

```django
{% if user.is_authenticated %}
    Привіт, {{ user.username }}!
    <form method="post" action="{% url 'logout' %}">
        {% csrf_token %}
        <button>Вийти</button>
    </form>
{% else %}
    <a href="{% url 'login' %}?next={{ request.path|urlencode }}">Увійти</a>
{% endif %}

{% if perms.my_app.add_article %}
    <a href="{% url 'article_create' %}">Нова стаття</a>
{% endif %}
```

`user` і `perms` у шаблоні з'являються самі — їх кладе context processor
`auth` (перевірено: для аноніма `AnonymousUser` і `PermWrapper`).

### 0.7c. Context processors — що треба знати

**Що це.** Функція `(request) -> dict`. Django викликає її на **кожен**
рендер шаблону з `request` і домішує словник у контекст. Тобто це
«глобальні змінні для всіх шаблонів», щоб не передавати їх з кожної
view.

**Наші — `my_app/context_processors.py`:**

```python
def current_year(request: HttpRequest) -> dict:
    """Поточний рік."""
    return {"current_year": timezone.localdate().year}


def site_settings(request: HttpRequest) -> dict:
    """Дані сайту."""
    return {
        "SITE_NAME": settings.SITE_NAME,
        "CURRENT_YEAR": datetime.date.today().year,
    }
```

**Реєстрація — `settings.py`**, повний шлях до функції:

```python
TEMPLATES = [{
    ...
    "OPTIONS": {
        "context_processors": [
            "django.template.context_processors.request",       # {{ request }}
            "django.contrib.auth.context_processors.auth",      # {{ user }}, {{ perms }}
            "django.contrib.messages.context_processors.messages",  # {{ messages }}
            "my_app.context_processors.current_year",           # наші
            "my_app.context_processors.site_settings",
        ],
    },
}]
```

**Перевірено прогоном (`DjangoProject2`, Django 6.1.1):**

| Що | Результат |
|---|---|
| реальний список у рушії | **6**, а не 5: першим іде `django.template.context_processors.csrf` — Django додає його **сам**, у settings його писати не треба |
| `{{ current_year }}\|{{ SITE_NAME }}\|{{ request.path }}\|{{ request.GET.q }}\|{{ user }}` з `request` на `/about/?q=1` | `2026\|Мій сайт\|/about/\|1\|AnonymousUser` |
| той самий шаблон **без** `request` (`Template.render({})`) | `[][]` — процесори **не викликались**, усе порожньо, без помилки |
| view передала `{"current_year": 1999}` | `1999` — **контекст view перемагає** процесор |
| 3 рендери шаблону `hello`, процесор з `Article.objects.count()` | процесор викликано **3** рази, **3** SQL-запити — хоча шаблон змінну навіть не використовує |
| процесор без `return` | `TypeError: Context processor bad didn't return a dictionary.` |
| у settings помилка в імені функції | `ImportError: Module "…" does not define a "nope" attribute/class` — падає **кожна** сторінка |
| `{{ perms.my_app.add_article }}` для `admin` | `True`, **0** запитів — суперкористувачу дозволено все без перевірки в базі |

**Коли процесор працює, а коли ні:**

| Рендер | Процесори |
|---|---|
| `render(request, "x.html", ctx)` | ✅ |
| CBV (`TemplateView`, `ListView`…) | ✅ (`TemplateResponse` з `request`) |
| `render_to_string("x.html", ctx, request=request)` | ✅ |
| `render_to_string("x.html", ctx)` без `request` | ❌ |
| `Template("…").render(Context(ctx))` | ❌ |

**Процесор, view чи тег — що коли:**

| Потрібно | Інструмент |
|---|---|
| дані на **кожній** сторінці, дешеві (рік, назва сайту, `user`) | context processor |
| дані **однієї** сторінки | контекст view |
| дані **кількох** сторінок, або дорогі (запит у базу) | свій тег (`simple_tag`/`inclusion_tag`, урок 15): рахує лише там, де його викликали |

**Пастки:**

- **Процесор працює на кожен рендер.** Запит у базу в процесорі — це
  зайвий запит на **кожній** сторінці, навіть на тій, де результат не
  потрібен. Для важкого — тег або ліниве значення.
- **Ім'я з view перекриває процесор.** Назвете змінну у view `user` чи
  `messages` — сховаєте справжні. Свої ключі робіть унікальними.
- **Повертати лише `dict`.** Забули `return` — `TypeError` на всіх
  сторінках.
- **Помилка в рядку в `settings`** ламає **весь** сайт, не одну сторінку.
- `site_settings` повертає `CURRENT_YEAR` через `datetime.date.today()`,
  а `current_year` — через `timezone.localdate()`. Два однакові ключі з
  різних процесорів — дубль; правильно `timezone.localdate()` (часовий
  пояс з `TIME_ZONE`, урок 15, розділ 5).

**Місток до уроку 16:** `auth` — теж context processor, як наш
`current_year`. Він кладе в кожен шаблон `user` (поточний користувач або
`AnonymousUser`) і `perms` (обгортку над правами). Через них шаблон
вирішує, що показати: «Увійти» чи «Вийти», кнопку «Нова стаття» чи ні.

### 0.8. Питання для самоперевірки

1. Чим `{{ }}` відрізняється від `{% %}`? Що буде, якщо написати
   `{{ for x in items }}`?
2. Чому `{% extends %}` має бути першим? Що станеться з текстом
   дочірнього шаблону поза `{% block %}`?
3. `extends` проти `include` — коли що?
4. Змінної `{{ usre.name }}` (з помилкою) немає в контексті. Що побачить
   користувач? Чому це небезпечно для налагодження?
5. Що робить автоекранування, і чому `|safe` на тексті коментаря
   користувача — дірка?
6. Чим context processor кращий за передачу `current_year` у кожну view?
7. Навіщо `__init__.py` у `templatetags/` і чому новий тег не видно без
   перезапуску?

### 0.9. Місток до уроку 16 — безпека вже є в проєкті, але «наосліп»

Перевірено на `DjangoProject2` (Django 6.1.1) перед уроком:

| Що є | Звідки | Що показав прогін |
|---|---|---|
| `{{ user }}` у будь-якому шаблоні | context processor `django.contrib.auth.context_processors.auth` — **вже** в `settings.py`, як наш `current_year` | — |
| `request.user` у view | `AuthenticationMiddleware` | анонім — `AnonymousUser`, `is_authenticated == False` |
| охоронець `LoginRequiredMixin` | `UserArticleListView`, урок 14 | `GET /my-articles/` → **302** на `/accounts/login/?next=/my-articles/` |
| сторінка входу | **немає** | `GET /accounts/login/` → **404** |
| `{% csrf_token %}` у 4 формах | `CsrfViewMiddleware` | POST **без** токена → **403** (до view навіть не дійшло) |
| пароль `admin` | `auth_user.password` | у базі не пароль, а `pbkdf2_sha256$1500000$…` — **хеш**, 1,5 млн ітерацій |
| `manage.py check --deploy` | — | **8 проблем**: `DEBUG=True`, порожній `ALLOWED_HOSTS`, `SECRET_KEY` з префіксом `django-insecure-`, cookie без `Secure`, немає HSTS/SSL-редиректу, консольна пошта |

Отже, тема уроку 16 — закрити ці дірки:

- **автентифікація** («хто ти?») — `login`/`logout`, `LoginView`,
  реєстрація, `UserCreationForm`, `LOGIN_URL`/`LOGIN_REDIRECT_URL`;
- **авторизація** («що тобі можна?») — `is_staff`, групи, permissions,
  `@login_required`, `@permission_required`, `PermissionRequiredMixin`,
  `{% if perms.my_app.add_article %}`;
- **безпека** — CSRF, XSS (автоекранування з 0.1), SQL-ін'єкції (урок 11),
  хешування паролів, налаштування для продакшну.

У 1С це **Пользователи + Роли + Права**: автентифікація — вхід під
користувачем, авторизація — роль із галочками на об'єкти. Відмінність:
у 1С права перевіряє платформа сама, а в Django **кожну view треба
закрити явно** — без міксина чи декоратора сторінку відкриє будь-хто.

---

## 1. Своя модель користувача — `CustomUser`

### 1.1. Навіщо

Стандартний `auth.User` має лише `username`, `first_name`, `last_name`,
`email`, пароль, прапорці (`is_staff`, `is_active`, `is_superuser`),
групи й права. Телефон, дату народження, аватар у нього не додати:
це чужа модель із чужою міграцією. Тому Django радить **на старті
кожного проєкту** заводити свою модель, навіть порожню (`pass`):
потім додати поле — звичайна міграція, а замінити модель — біль (1.4).

### 1.2. Код — проєкт `Урок 16/практика/auth_project`, застосунок `users`

> Перший варіант (поля вгадані, вхід по `username`). Після скріну
> викладача модель у проєкті замінено на його — розділ 1.7.

`users/models.py`:

```python
from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    """Користувач."""

    phone = models.CharField("телефон", max_length=20, blank=True)
    birth_date = models.DateField("дата народження", null=True, blank=True)
    bio = models.TextField("про себе", blank=True)

    class Meta:
        verbose_name = "користувач"
        verbose_name_plural = "користувачі"

    def __str__(self) -> str:
        return self.username
```

`settings.py`:

```python
INSTALLED_APPS = [..., 'users']
AUTH_USER_MODEL = 'users.CustomUser'      # "застосунок.Модель", не шлях до файлу
```

`users/admin.py` — наслідуємо **`UserAdmin`**, а не `ModelAdmin`: він
уміє хешувати пароль, має форму зміни пароля і поля груп/прав.

```python
@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Користувачі."""

    list_display = ["username", "email", "phone", "is_staff"]
    fieldsets = UserAdmin.fieldsets + (
        ("Додатково", {"fields": ("phone", "birth_date", "bio")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Додатково", {"fields": ("phone", "birth_date", "bio")}),
    )
```

Порядок: модель → `AUTH_USER_MODEL` → `makemigrations users` →
**перший** `migrate` → `createsuperuser`.

### 1.3. Перевірено прогоном (Django 6.1.1)

| Що | Результат |
|---|---|
| `makemigrations users` | `0001_initial` — `Create model CustomUser` |
| `get_user_model()` | `users.models.CustomUser`, таблиця `users_customuser` (а не `auth_user`) |
| `create_superuser('admin', …, phone='+380…')` | додаткові поля приймає одразу, пароль — `pbkdf2_sha256$1500000$…` |
| `from django.contrib.auth.models import User; User.objects.count()` | **`AttributeError: Manager isn't available; 'auth.User' has been swapped for 'users.CustomUser'`** |
| адмінка: список / додати / змінити | 200 / 200 / 200 |
| `manage.py check` | 0 проблем |

### 1.4. Пастка — заміна посеред проєкту (перевірено на копії `DjangoProject2`)

У `DjangoProject2` база вже створена зі стандартним `User`. Додали
`users.CustomUser` + `AUTH_USER_MODEL` → `makemigrations` проходить, а
`migrate`:

```
InconsistentMigrationHistory: Migration admin.0001_initial is applied
before its dependency users.0001_initial on database 'default'.
```

Причина: таблиця журналу адмінки (`admin.0001`) має FK на модель
користувача, і її міграція вже застосована до старого `auth_user`.
Варіанти: нова база (дані зникнуть) або ручне перенесення даних — тому
й заводимо `CustomUser` **до першого `migrate`**. Сам `DjangoProject2`
не чіпали — перевіряли на копії.

### 1.5. Як посилатися на користувача з інших місць

| Де | Як | Чому не `CustomUser` напряму |
|---|---|---|
| `ForeignKey` у моделях | `settings.AUTH_USER_MODEL` (рядок) | модель ще може бути не завантажена; застосунок не прив'язаний до конкретного `users` |
| у коді (view, форми, shell) | `get_user_model()` | повертає ту модель, що в settings |
| у шаблоні | `{{ user }}`, `{{ user.phone }}` | кладе context processor `auth` (розділ 0.7c) |

`from django.contrib.auth.models import User` після заміни — **помилка**
(див. 1.3). Так само зламається стандартна `UserCreationForm` — вона
прив'язана до `User`; для реєстрації треба своя форма з
`model = CustomUser` (далі в уроці).

### 1.6. `AbstractUser` чи `AbstractBaseUser`

| | `AbstractUser` | `AbstractBaseUser` |
|---|---|---|
| що дає | усе як у `User` + ваші поля | лише пароль і `last_login` |
| `username`, групи, права | є | писати самому (+ `PermissionsMixin`) |
| менеджер | готовий `UserManager` | свій з `create_user`/`create_superuser` |
| коли | майже завжди | вхід лише по email/телефону без `username` |

У 1С аналог — **розширити довідник «Пользователи»** реквізитами. Різниця:
у 1С реквізит можна додати будь-коли, а в Django саму модель
користувача обирають один раз на старті.

---

### 1.7. За викладачем: вхід по email — `USERNAME_FIELD`

**Код зі скріну** (у викладача — `my_app/models.py` у `DjangoProject2`):

```python
class CustomUser(AbstractUser):
    email = models.EmailField(verbose_name='Email', max_length=100, unique=True)
    phone_number = models.CharField(verbose_name='Phone number', max_length=20,
                                    unique=True, blank=True, null=True)
    is_verified = models.BooleanField(default=False, verbose_name='Verified')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['phone_number']
```

| Рядок | Що робить |
|---|---|
| `email = EmailField(..., unique=True)` | **перевизначає** `email` з `AbstractUser` (там він `blank=True` і **не** унікальний). Для входу по email унікальність обов'язкова — інакше `auth.E003` |
| `phone_number … unique=True, blank=True, null=True` | телефон необов'язковий, але неповторний. `null=True` тут **потрібен**: порожні значення зберігаються як `NULL`, а `NULL` не порушує `unique` (два `''` — порушили б) |
| `is_verified` | прапорець «пошту підтверджено», на майбутнє (лист з посиланням) |
| `USERNAME_FIELD = 'email'` | **яким полем входити**: форма входу, `authenticate()`, `createsuperuser` питають email |
| `REQUIRED_FIELDS = ['phone_number']` | що **додатково** питає `createsuperuser` (крім `USERNAME_FIELD` і пароля). Лише для цієї команди, на форми не впливає |

У `settings.py` викладача: `AUTH_USER_MODEL = 'my_app.CustomUser'`.

**Повторено в `auth_project` (застосунок `users`) і прогнано — три
проблеми:**

**1. `createsuperuser` падає.** `AbstractUser` приносить стандартний
`UserManager`, а в нього `create_user(username, email, password)` —
`username` першим обов'язковим аргументом:

```
createsuperuser --email admin@example.com --phone_number +380…
TypeError: UserManager.create_superuser() missing 1 required positional argument: 'username'
```

Те саме в `U.objects.create_user(email=…, password=…)`. Ліки — **свій
менеджер**, `users/managers.py`:

```python
class CustomUserManager(BaseUserManager):
    """Менеджер користувачів."""

    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        """Звичайний користувач."""
        if not email:
            raise ValueError("Email обов'язковий")
        email = self.normalize_email(email)
        extra_fields.setdefault("username", email)      # username лишився унікальним — заповнюємо
        if not extra_fields.get("phone_number"):
            extra_fields["phone_number"] = None         # '' двічі зламало б unique
        user = self.model(email=email, **extra_fields)
        user.set_password(password)                     # хеш, а не пароль
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        """Суперкористувач."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Суперкористувач має бути is_staff і is_superuser")
        return self.create_user(email, password, **extra_fields)
```

У моделі: `objects = CustomUserManager()`. Після цього:
`Superuser created successfully.`, `create_user(email='Ivan@X.COM')` →
username і email `Ivan@x.com` (`normalize_email` знижує регістр лише
**домену**).

**2. `username` нікуди не подівся.** `AbstractUser.username` лишається
обов'язковим і унікальним. Без менеджера `create_user('ivan', email=…)`
працює, але тоді `username` треба вигадувати. Два шляхи:

| Шлях | Як |
|---|---|
| лишити `username` (як у викладача) | менеджер підставляє `username = email` (наш варіант) |
| прибрати `username` зовсім | у моделі `username = None` + свій менеджер обов'язково + у `UserAdmin` замінити `username` у `fieldsets`, `list_display`, `ordering`, `search_fields` |

**3. Адмінка «Додати користувача» — 500 на другому користувачі.** Форма
додавання `UserAdmin` питає лише `username` і пароль. Перший користувач
зберігся з `email=''`, другий:

```
IntegrityError: UNIQUE constraint failed: users_customuser.email
```

Ліки — свої `add_fieldsets` в `users/admin.py`:

```python
add_fieldsets = (
    (None, {"fields": ("email", "username", "phone_number",
                       "password1", "password2")}),
)
ordering = ["email"]
```

Після цього: два користувачі — 302 (створено), дубль email — 200 з
помилкою форми «Користувач з таким Email вже існує.», без 500.

**Ще перевірено:**

| Що | Результат |
|---|---|
| `createsuperuser --noinput` без `--phone_number` | `CommandError: You must use --phone_number with --noinput.` — `REQUIRED_FIELDS` працює |
| `authenticate(username='admin@example.com', password='admin')` | користувач — параметр **все одно** зветься `username`, а шукає по `USERNAME_FIELD` |
| `authenticate(username='ivan', …)` | `None` — по старому `username` увійти вже не можна |
| вхід в адмінку з email | 302 на `/admin/` |
| `manage.py check` | 0 проблем |

**Важливо для `DjangoProject2` викладача:** база там уже є, тож
`AUTH_USER_MODEL = 'my_app.CustomUser'` дасть
`InconsistentMigrationHistory` (розділ 1.4). Викладач, імовірно, видалить
`db.sqlite3` і всі міграції — тоді зникнуть і статті, курси, книги.

---

### 1.8. Те саме в `DjangoProject2` — як у викладача, без втрати даних

Щоб іти за викладачем далі, `CustomUser` додано і в `DjangoProject2`
(`my_app`), `AUTH_USER_MODEL = 'my_app.CustomUser'`. Бази вже була —
тому по кроках:

| Крок | Що зроблено |
|---|---|
| 1. бекап | копія `db.sqlite3` і `my_app/migrations/` у scratchpad |
| 2. вивантаження | `dumpdata my_app` (46 об'єктів) і `dumpdata auth.user` (1) у JSON |
| 3. код | `CustomUser` у `models.py` (код викладача + `objects = CustomUserManager()`), менеджер — у `managers.py`, `CustomUserAdmin(UserAdmin)` з `add_fieldsets` — в `admin.py` |
| 4. міграція | `CreateModel CustomUser` вписано **в `0001_initial`** + залежність від `auth.0012`; `makemigrations --check` → `No changes detected` |
| 5. нова база | старий `db.sqlite3` видалено, `migrate` — усі 9 міграцій OK |
| 6. дані назад | у JSON користувача `"model": "auth.user"` → `"my_app.customuser"` (+ `phone_number: null`, `is_verified: false`), `loaddata` — `Installed 47 object(s)` |

**Чому в `0001`, а не в новій `0010`.** Документація Django: модель з
`AUTH_USER_MODEL` має створюватися в **першій** міграції свого застосунку.
`admin.0001` і наша `0009_article` залежать від користувача через
`swappable_dependency`, а та вказує на `my_app.__first__`, тобто на
`0001`. Модель у `0010` — посилання «з минулого в майбутнє».

**Перевірено:** усі моделі з тими самими кількостями (Category 3, Course
3, Book 7, Product 7, Article 1 …), `admin` той самий (id 1), автор
статті — він; вхід в адмінку — `admin@example.com` / `admin` → 302;
сторінки `/`, `/articles/`, `/my-articles/`, `/books/`, `/courses/`,
`/about/`, `/catalog/`, `/blog/`, адмінка користувачів (список, додати),
статей — усі 200. `check` — 0 проблем.

**Важливо:** логін тепер **email**, не `admin`. Змінено файл
`0001_initial.py`, що вже лежить у git (коміт `0e76bad`) — у
`git diff` це видно.

---

## 2. Види атак на вебзастосунок і що робить Django

### 2.1. Карта атак

| # | Атака | Суть | Захист у Django | Що робимо ми |
|---|---|---|---|---|
| 1 | **DoS / DDoS** (Denial of Service) | завалити сервер запитами чи важкими запитами, щоб він не відповідав іншим. DDoS — з тисяч машин (ботнет) | частково: ліміти розміру тіла (`DATA_UPLOAD_MAX_MEMORY_SIZE` 2,5 МБ) і кількості полів (`DATA_UPLOAD_MAX_NUMBER_FIELDS` 1000) | основне — **не в Django**: nginx `limit_req`, Cloudflare, rate limit; у коді — пагінація, без «важких» запитів без кешу |
| 2 | **Brute force / credential stuffing** | перебір паролів; або паролі, що злили з інших сайтів | ❌ **ліміту спроб немає**; лише повільний хеш і валідатори паролів | `django-axes` / rate limit на `/login/`, 2FA |
| 3 | **SQL-ін'єкція** | шматок SQL у полі вводу: `' OR 1=1 --` | ✅ ORM завжди передає параметри окремо | ніколи f-рядки в `raw()`/`extra()`/`cursor.execute()` (урок 11: `raw` з f-string повернув усі 5 книг) |
| 4 | **XSS** (Cross-Site Scripting) | `<script>` у коментарі виконується в браузері інших — краде cookie, робить дії від їхнього імені | ✅ автоекранування `{{ }}` | не `\|safe` / `autoescape off` / `mark_safe` на введенні користувача; `format_html` замість f-рядків (урок 12) |
| 5 | **CSRF** (Cross-Site Request Forgery) | чужий сайт відправляє форму на наш від імені залогіненого користувача | ✅ `CsrfViewMiddleware` + `{% csrf_token %}` | токен у **кожній** POST-формі; зміни — лише POST (видалення — урок 12) |
| 6 | **Clickjacking** | наш сайт у прозорому `<iframe>` поверх чужої кнопки — користувач «клікає» по нашій | ✅ `XFrameOptionsMiddleware` → `X-Frame-Options: DENY` | нічого, не вимикати |
| 7 | **Викрадення / фіксація сесії** | вкрасти cookie `sessionid` (XSS, відкритий Wi-Fi) або підсунути свій | ✅ `HttpOnly` (JS не бачить cookie), `login()` міняє ключ сесії | HTTPS + `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` |
| 8 | **MITM** (людина посередині) | перехоплення трафіку між браузером і сервером | — | HTTPS, `SECURE_SSL_REDIRECT`, HSTS (`SECURE_HSTS_SECONDS`) |
| 9 | **IDOR** (доступ до чужого об'єкта) | змінити `/orders/5/` на `/orders/6/` — і бачиш чуже | ❌ Django не знає, що «чуже» | фільтр по власнику: `OwnerQuerysetMixin` з уроку 14, `get_object_or_404(Order, pk=pk, user=request.user)` |
| 10 | **Обхід авторизації** | сторінку забули закрити | ❌ кожну view закриваємо явно | `LoginRequiredMixin`, `@login_required`, `PermissionRequiredMixin` (далі в уроці) |
| 11 | **Open redirect** | `?next=https://evil.com` після входу — на фішинговий сайт | ✅ `url_has_allowed_host_and_scheme` у `LoginView` | свої редиректи — через ту саму функцію |
| 12 | **Host header** | підмінений `Host:` → отруєні посилання в листах «скинути пароль» | ✅ `ALLOWED_HOSTS` → 400 | заповнити `ALLOWED_HOSTS` на проді |
| 13 | **Витік інформації** | сторінка помилки з `DEBUG=True` показує код, settings, усі URL | ✅ при `DEBUG=False` — коротка 404/500 | `DEBUG=False`, свої `404.html`/`500.html` (урок 14), `SECRET_KEY` з env, не в git |
| 14 | **Mass assignment** | у POST дописати `is_staff=1` — і поле збережеться | ✅ якщо `ModelForm.fields` перелічені явно | ніколи `fields = "__all__"` для форм користувача |
| 15 | **Завантаження файлів** | `.html`/`.svg` зі скриптом чи `.php` замість аватарки | частково (`ImageField` перевіряє, що це картинка) | обмежити розширення й розмір; `MEDIA` — не віддавати як код |
| 16 | **Вразливі залежності** | стара версія Django/бібліотеки з відомою дірою | — | оновлюватися, `pip-audit` |
| 17 | **Соціальна інженерія / фішинг** | лист «підтвердіть пароль» | — | 2FA, навчання людей |

### 2.2. Перевірено прогоном (`DjangoProject2`, `DEBUG=True`)

| Що | Результат | Висновок |
|---|---|---|
| заголовки відповіді `/about/` | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Cross-Origin-Opener-Policy: same-origin` | захист від clickjacking і MIME-підміни — **з коробки** (`SecurityMiddleware`, `XFrameOptionsMiddleware`) |
| **20 неправильних паролів** поспіль на `/admin/login/` | усі **200**, жодного блокування, 9,3 с | **brute force ніхто не зупиняє** — лише повільний хеш |
| один хеш пароля | `pbkdf2_sha256`, **1 500 000** ітерацій, ~470 мс | на кожну спробу сервер витрачає майже пів секунди CPU — сам перебір **стає DoS-атакою** |
| вхід з `?next=https://evil.com/` | редирект на `/accounts/profile/`, **не** на evil.com | open redirect заблоковано; `/accounts/profile/` — дефолтний `LOGIN_REDIRECT_URL` (у нас 404, налаштуємо) |
| запит з `Host: evil.com` | **400** `DisallowedHost` | `ALLOWED_HOSTS` працює навіть порожній (при `DEBUG=True` пускає лише localhost) |
| POST з 1100 полями | **400** `TooManyFieldsSent` | ліміт 1000 полів — захист від DoS через розбір форми |
| `/nope-404/` при `DEBUG=True` | 404 зі **списком усіх URL** проєкту (`admin/`, `my-articles/`, …) | карта сайту для атакувальника — `DEBUG=False` на проді обов'язково |
| POST без CSRF-токена | **403** (розділ 0.9) | — |
| `session cookie` | `HttpOnly=True`, `Secure=False` | JS cookie не бачить; `Secure` вмикаємо з HTTPS |

### 2.3. DoS — детальніше

| Вид | Як | Чим захищатися |
|---|---|---|
| **флуд** (HTTP flood) | тисячі запитів на секунду | rate limit на nginx / CDN (Cloudflare), не в Python |
| **DDoS** | те саме з ботнету — тисячі IP | лише інфраструктура: CDN, фільтрація провайдера |
| **важкий запит** | одна сторінка, що робить N+1 чи `count()` на мільйон рядків, — 100 запитів кладуть базу | `select_related`, пагінація, індекси, кеш (уроки 8, 11, 13) |
| **через вхід** | перебір паролів = 470 мс CPU на спробу (2.2) | ліміт спроб на `/login/` |
| **Slowloris** | тримати тисячі з'єднань відкритими, надсилаючи по байту | таймаути на nginx/gunicorn |
| **великі тіла** | POST на гігабайт, мільйон полів | `DATA_UPLOAD_MAX_*` (є), `client_max_body_size` у nginx |
| **ReDoS** | рядок, на якому регулярний вираз «зависає» | прості regex, ліміт довжини поля (`max_length`) |

**Важливо:** від DoS Django захищає мало, і так задумано: до моменту, коли
запит дійшов до Python, сервер уже витратив ресурси. Тому основний захист
стоїть **перед** Django — у nginx/CDN.

### 2.4. Перевірка проєкту одною командою

```bash
python manage.py check --deploy
```

У `DjangoProject2` — 8 зауважень (розділ 0.9): `DEBUG`, `ALLOWED_HOSTS`,
`SECRET_KEY`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`,
`SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, пошта. Закривають пункти
6–8, 12, 13 таблиці 2.1.

У 1С аналоги: brute force — обмеження спроб входу в налаштуваннях
автентифікації (у Django з коробки цього немає); IDOR — RLS (обмеження
на рівні записів): у 1С його задає роль, у Django — фільтр у
`get_queryset()`.

---

## 3. XSS — Cross-Site Scripting

### 3.1. Суть

Атакувальник змушує **наш** сайт віддати **його** JavaScript браузеру
**іншого** користувача. Браузер не відрізняє «скрипт сайту» від
«скрипту з коментаря» — виконує все. Скрипт працює від імені жертви:
читає сторінку, шле запити з її cookie (обходячи навіть CSRF — токен
він бачить на сторінці), підміняє форму входу, краде `document.cookie`
(якщо cookie не `HttpOnly`).

| Вид | Де живе шкідливий код | Приклад |
|---|---|---|
| **Stored** (збережений) | у **базі**: коментар, стаття, ім'я в профілі | бачить **кожен**, хто відкрив сторінку — найнебезпечніший |
| **Reflected** (відбитий) | у **URL**: `/search/?q=<script>…` — сайт показує `q` на сторінці | жертві надсилають посилання |
| **DOM-based** | у **JS на клієнті**: `el.innerHTML = location.hash` | сервер навіть не бачить |

### 3.2. Захист Django — автоекранування (перевірено, `DjangoProject2`)

Payload: `<script>alert(document.cookie)</script>`

| Шаблон | Результат | |
|---|---|---|
| `<p>{{ c }}</p>` | `&lt;script&gt;alert(…)&lt;/script&gt;` | ✅ текст, не код |
| `<p>{{ c\|safe }}</p>` | `<script>alert(…)</script>` | ❌ **дірка** |
| `{% autoescape off %}{{ c }}{% endautoescape %}` | `<script>…` | ❌ **дірка** |
| `mark_safe(c)` у view | `<script>…` | ❌ **дірка** |
| `format_html('<b>{}</b>', c)` | `<b>&lt;script&gt;…</b>` | ✅ |
| f-рядок `f'<b>{c}</b>'` + `mark_safe` (адмінка, урок 12) | `<b><script>…</b>` | ❌ **дірка** |
| **stored**: стаття з цим `content`, `GET /articles/<pk>/` | у HTML лише `&lt;script&gt;alert` | ✅ |

Автоекранування міняє 5 символів: `<` `>` `&` `"` `'` → `&lt;` `&gt;`
`&amp;` `&quot;` `&#x27;`.

### 3.3. Де автоекранування **не** рятує — перевірено

| Шаблон | Значення | Результат | Чому |
|---|---|---|---|
| `<a href="{{ u }}">` | `javascript:alert(1)` | `<a href="javascript:alert(1)">` ❌ | у рядку немає жодного з 5 символів — нічого екранувати; клік виконує JS |
| `<img alt={{ a }}>` (**без лапок**) | `x onerror=alert(1)` | `<img alt=x onerror=alert(1)>` ❌ | пробіл не екранується — новий атрибут |
| `<img alt="{{ a }}">` (з лапками) | `" onerror="alert(1)` | `alt="&quot; onerror=&quot;alert(1)"` ✅ | лапка екранована |
| `<script>var n = "{{ n }}";</script>` | `</script><script>alert(1)…` | екрановано ✅, але | HTML-екранування в JS-контексті — не та мова; надійно — `json_script` |
| `{{ d\|json_script:"data" }}` | словник з `</script>` | `</script>` ✅ | правильний спосіб передати дані в JS |

**Правила:**

1. Атрибути — **завжди в лапках**: `alt="{{ x }}"`.
2. URL від користувача — перевіряти схему (лише `http`/`https`):
   `URLField` у моделі/формі валідує це, але **старі записи** й API —
   ні.
3. Дані в JS — лише `json_script`, не `"{{ }}"` усередині `<script>`.
4. `|safe`, `mark_safe`, `autoescape off` — тільки для **свого** HTML.
   Потрібен HTML від користувача (редактор) — чистити бібліотекою
   (`nh3`/`bleach`) за білим списком тегів.
5. У JS — `textContent`, не `innerHTML`.
6. Додатковий рівень — заголовок **CSP** (`Content-Security-Policy`):
   браузер не виконує inline-скрипти. Django 6 має вбудований
   `ContentSecurityPolicyMiddleware`.
7. Cookie сесії `HttpOnly` (у Django — так за замовчуванням): навіть при
   XSS `document.cookie` не віддасть `sessionid`.

---

## 4. Middleware — проміжний шар

### 4.1. Що це

**Middleware** — клас, через який проходить **кожен** запит **до** view
і **кожна** відповідь **після**. Шари як цибуля: запит іде зверху вниз
по списку `MIDDLEWARE`, відповідь — знизу вгору.

```
браузер → Security → Session → Common → Csrf → Auth → Messages → XFrame → urls → view
браузер ← Security ← Session ← Common ← Csrf ← Auth ← Messages ← XFrame ←────── view
```

Схожий на міксин `dispatch()` з уроку 14 (своє «до» → далі → своє
«після»), але міксин висить на **одній** view, а middleware — на
**всьому** сайті.

У 1С найближче — обробник `ПередНачаломРаботыСистемы` / підписка на
подію, але для **кожного** HTTP-запиту.

### 4.2. Стандартні 7 у `DjangoProject2` — і хто з них про безпеку

| # | Middleware | Що робить | Безпека |
|---|---|---|---|
| 1 | `SecurityMiddleware` | заголовки `nosniff`, `Referrer-Policy`, `COOP`; HTTPS-редирект і HSTS (якщо увімкнені в settings) | MITM, MIME-підміна |
| 2 | `SessionMiddleware` | читає cookie `sessionid` → `request.session` | основа входу |
| 3 | `CommonMiddleware` | `APPEND_SLASH`: `/about` → **301** на `/about/` (перевірено); `DISALLOWED_USER_AGENTS` | — |
| 4 | `CsrfViewMiddleware` | POST без токена → **403** | CSRF |
| 5 | `AuthenticationMiddleware` | `request.user` з сесії (ліниво) | основа авторизації |
| 6 | `MessageMiddleware` | `messages.success(...)` між запитами | — |
| 7 | `XFrameOptionsMiddleware` | `X-Frame-Options: DENY` | clickjacking |

### 4.3. Порядок важливий — перевірено (`override_settings(MIDDLEWARE=…)`)

| Експеримент | Результат |
|---|---|
| `Authentication` **вище** `Session` | `ImproperlyConfigured: The Django authentication middleware requires session middleware to be installed` |
| прибрати `AuthenticationMiddleware` | `AttributeError: 'WSGIRequest' object has no attribute 'user'` на `/my-articles/` |
| з `Csrf`, POST без токена | **403** |
| **без** `Csrf`, POST без токена | **200** — форма прийнята, захисту немає |
| без `XFrameOptions` | заголовка `X-Frame-Options` немає — сайт можна вбудувати в чужий `<iframe>` |

Правило: `Security` — **першим**; `Session` — **до** `Auth` і
`Messages`; свої middleware, яким потрібен `request.user`, — **після**
`Auth`.

### 4.4. Свій middleware — шаблон

```python
class TimingMiddleware:
    """Час запиту."""

    def __init__(self, get_response):
        self.get_response = get_response        # наступний шар (або view)

    def __call__(self, request):
        start = time.monotonic()                # ДО view
        response = self.get_response(request)   # далі по ланцюжку
        duration = time.monotonic() - start     # ПІСЛЯ view
        response["X-Response-Time"] = f"{duration * 1000:.0f}ms"
        return response                         # обов'язково повернути
```

Підключення — рядок у `MIDDLEWARE`: `'my_app.middleware.TimingMiddleware'`.

`__init__` викликається **один раз** при старті сервера, `__call__` —
на **кожен** запит. Повернути відповідь, не викликавши
`get_response`, — означає **зупинити** запит (так працюють 403 від Csrf
і 400 від `ALLOWED_HOSTS`).

---

## 5. OAuth 2.0 — «Увійти через Google»

> Розділ теоретичний: живий прогін потребує ключів Google
> (`client_id`/`secret`) і пакета `django-allauth`, яких у venv немає.

### 5.1. Суть одним абзацом

**OAuth 2.0** — протокол **делегування доступу**: користувач дозволяє
нашому сайту щось зробити з його даними на **іншому** сервісі (Google,
GitHub), **не віддаючи нам пароль**. Google видає нашому сайту
**токен** — тимчасовий ключ з обмеженими правами (**scope**: «лише email
і ім'я»).

Сам по собі OAuth — про **авторизацію** («що можна»), а не про
**автентифікацію** («хто ти»). «Увійти через Google» — це **OpenID
Connect (OIDC)**: надбудова над OAuth 2.0, яка додає `id_token` (JWT з
email, ім'ям, `sub` — id користувача в Google).

### 5.2. Чотири ролі

| Роль | Хто | У прикладі «Увійти через Google» |
|---|---|---|
| **Resource Owner** | власник даних | користувач |
| **Client** | застосунок, що просить доступ | наш Django-сайт |
| **Authorization Server** | видає токени, показує «Дозволити?» | `accounts.google.com` |
| **Resource Server** | зберігає дані, приймає токен | API Google (профіль, Gmail, Drive) |

### 5.3. Authorization Code Flow — основний, по кроках

```
1. Користувач: «Увійти через Google» на нашому сайті
2. Наш сайт → редирект браузера на Google:
   https://accounts.google.com/o/oauth2/v2/auth
       ?client_id=…            ← хто просить (наш сайт, видано в Google Console)
       &redirect_uri=…/callback/  ← куди повернути (має збігатися з Console)
       &response_type=code
       &scope=openid email profile
       &state=випадковий_рядок    ← захист від CSRF
       &code_challenge=…          ← PKCE
3. Google: вхід (пароль вводиться на сайті GOOGLE, не нашому) + «Дозволити сайту X бачити email?»
4. Google → редирект назад: /callback/?code=ОДНОРАЗОВИЙ_КОД&state=…
5. Наш СЕРВЕР (не браузер) → POST https://oauth2.googleapis.com/token
       code + client_id + client_secret + code_verifier
6. Google → { access_token, id_token, refresh_token?, expires_in }
7. Наш сервер читає id_token (email, sub) → знаходить/створює CustomUser → login()
```

**Чому так складно, а не одразу токен:** `code` проходить через браузер
(його можна підглянути в історії, логах), але сам по собі марний — обмін
на токен вимагає `client_secret`, який живе **лише на сервері**.

### 5.4. Словник

| Термін | Що це |
|---|---|
| `client_id` | публічний ідентифікатор нашого застосунку |
| `client_secret` | пароль застосунку — **лише на сервері**, у env, не в git |
| `redirect_uri` | адреса повернення; Google перевіряє **точний** збіг з Console — інакше `redirect_uri_mismatch` |
| `scope` | які права просимо: `openid email profile` |
| `state` | випадковий рядок; перевіряємо, що повернувся той самий — захист від CSRF при вході |
| `code` | одноразовий код, живе хвилини |
| **access token** | ключ до API, короткий (≈ година) |
| **refresh token** | отримати новий access token без повторного входу; довгий — зберігати як пароль |
| `id_token` | JWT з даними користувача (лише OIDC) |
| **PKCE** | `code_verifier`/`code_challenge` — захист коду від перехоплення; обов'язковий для мобільних/SPA, рекомендований усім |

### 5.5. Інші потоки (grant types)

| Потік | Коли | Статус |
|---|---|---|
| Authorization Code (+ PKCE) | вхід користувача: сайт, мобільний, SPA | ✅ основний |
| Client Credentials | сервер ↔ сервер, без користувача (наш бекенд до чужого API) | ✅ |
| Device Code | телевізор, консоль: «відкрийте google.com/device, введіть код» | ✅ |
| Refresh Token | оновити access token | ✅ |
| Implicit | токен одразу в URL браузера | ❌ застарів (OAuth 2.1 прибирає) |
| Password (ROPC) | застосунок бере логін/пароль сам | ❌ застарів — суперечить ідеї OAuth |

### 5.6. У Django

| Задача | Бібліотека |
|---|---|
| **«Увійти через Google/GitHub»** на нашому сайті (ми — Client) | `django-allauth` |
| **ми самі** видаємо токени іншим застосункам (ми — Authorization Server) | `django-oauth-toolkit` |
| токени для свого API/мобільного застосунку | DRF + `djangorestframework-simplejwt` (це JWT, **не** OAuth) |

Ескіз `django-allauth` (налаштування звіряти з документацією встановленої
версії — назви `ACCOUNT_*` змінювалися між версіями):

```python
# settings.py
INSTALLED_APPS += [
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
]
MIDDLEWARE += ["allauth.account.middleware.AccountMiddleware"]   # після Auth
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",                 # адмінка, звичайний вхід
    "allauth.account.auth_backends.AuthenticationBackend",       # allauth
]
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APP": {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "secret": os.environ["GOOGLE_CLIENT_SECRET"],
        },
        "SCOPE": ["profile", "email"],
    },
}

# urls.py
path("accounts/", include("allauth.urls")),
```

У Google Cloud Console → Credentials → OAuth client ID → Authorized
redirect URI: `http://127.0.0.1:8000/accounts/google/login/callback/`.

### 5.7. Пастки

- **`client_secret` у git** — витік; лише змінні оточення.
- **`redirect_uri`** має збігатися до символу: `127.0.0.1` ≠ `localhost`,
  слеш у кінці важливий.
- **Не перевірили `state`** — CSRF на вхід: атакувальник логінить жертву
  у **свій** акаунт. Бібліотеки роблять це самі; вручну — не забути.
- **OAuth ≠ автентифікація**: access token каже «маю доступ», а не «це
  Петро». Хто — з `id_token` (OIDC) після перевірки підпису.
- **Email від провайдера** — довіряти лише якщо `email_verified: true`,
  інакше чужий акаунт можна «приєднати» до свого email. Наш
  `CustomUser.is_verified` — саме для цього.
- Токени — як паролі: не в `localStorage`, не в логах, не в URL.

У 1С аналог — **OpenID-автентифікація** між базами (вхід в одну базу
через іншу) і вхід через OpenID Connect у веб-клієнті; ідея та сама —
пароль знає лише одна сторона.

---

## 6. За викладачем: `LOGIN_URL` і редиректи в `settings.py`

**На скріні** викладач дописує в кінець `settings.py`
`LOGIN_URL = '/login/'`, PyCharm підказує `LOGIN_REDIRECT_URL`.
У `DjangoProject2` додано трійку:

```python
LOGIN_URL = '/login/'          # куди охоронець відправляє анонімів
LOGIN_REDIRECT_URL = '/'       # куди після входу, якщо немає ?next=
LOGOUT_REDIRECT_URL = '/'      # куди після виходу
```

| Налаштування | За замовчуванням | Хто читає |
|---|---|---|
| `LOGIN_URL` | `/accounts/login/` | `LoginRequiredMixin`, `@login_required`, `redirect_to_login()` |
| `LOGIN_REDIRECT_URL` | `/accounts/profile/` | `LoginView`, коли `next` немає або він небезпечний (розділ 2.2: `next=evil.com` → `/accounts/profile/`) |
| `LOGOUT_REDIRECT_URL` | `None` — показати сторінку «ви вийшли» | `LogoutView` |

Можна писати не шлях, а **ім'я маршруту**: `LOGIN_URL = 'login'` —
Django сам зробить `reverse()`. Тоді зміна адреси в `urls.py` не зламає
налаштування.

**Перевірено:**

| Що | Результат |
|---|---|
| `redirect_to_login('/articles/create/')` | `/login/?next=/articles/create/` — нове налаштування працює |
| `GET /my-articles/` анонімом | **`/accounts/login/?next=/my-articles/`** — старе! |
| `GET /login/` | 404 — сторінки входу ще немає (наступний крок) |

**Пастка:** `UserArticleListView` (урок 14, `views.py:262`) має свій
атрибут `login_url = "/accounts/login/"`. Атрибут класу **перекриває**
`settings.LOGIN_URL`. Щоб усі view слухали settings — прибрати
`login_url` з view (не чіпали: код викладача з уроку 14, чекаємо, що
зробить він).

---

## 7. За викладачем: `django-allauth`

**На скрінах:** у `INSTALLED_APPS` додано
`'allauth'`, `'allauth.account'`, `'allauth.socialaccount'`,
`'allauth.socialaccount.providers.google'`; у проєктному `urls.py`
викладач починає новий `path()` — це `path('accounts/',
include('allauth.urls'))`.

**Повторено в `DjangoProject2`:**

```bash
pip install "django-allauth[socialaccount]"     # 65.19.7 + pyjwt, cryptography, oauthlib
```

```python
# settings.py
INSTALLED_APPS = [..., 'my_app',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]
MIDDLEWARE = [..., 'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',      # ← на скріні викладача цього НЕМАЄ
]

# DjangoProject2/urls.py
path('accounts/', include('allauth.urls')),
```

`migrate` — 15 нових міграцій (`account`, `socialaccount`).

**Пастка 1 — перевірено:** з самими `INSTALLED_APPS`, як на скріні,
проєкт не стартує:

```
ImproperlyConfigured: allauth.account.middleware.AccountMiddleware must be added to settings.MIDDLEWARE
```

**Перевірено прогоном:**

| Що | Результат |
|---|---|
| `/accounts/login/` | 200, поля `login`, `password`, `remember` |
| `/accounts/signup/` | 200 |
| `/accounts/password/reset/` | 200 |
| `/accounts/logout/` | GET залогіненим → 302 на `/` (`LOGOUT_REDIRECT_URL`) |
| вхід `admin@example.com` / `admin` | 302 на `/` (`LOGIN_REDIRECT_URL`) |
| вхід `admin` / `admin` (username) | 200 — не пустило |
| реєстрація `new@x.com` | 302, створено `CustomUser` + запис `EmailAddress(verified=False)`; лист «підтвердіть e-mail» надруковано в консоль (`MAILERS` — console) |
| `/my-articles/` анонімом | 302 на `/accounts/login/?next=…` — тепер **200**, бо адреса з `login_url` у view (урок 14) збіглася з allauth |
| `/login/` (`LOGIN_URL` з розділу 6) | **404** — allauth живе на `/accounts/login/` |
| `/accounts/google/login/` | **500 `SocialApp.DoesNotExist`** — ключів Google ще немає |

Тестового користувача `newbie` видалено.

**Чому вхід по email, хоча allauth «думає» про username.** Перевірено:
`ACCOUNT_LOGIN_METHODS = {'username'}` (за замовчуванням), поля
реєстрації `email, username, password1, password2`, підтвердження пошти
`optional`. allauth передає введене в `authenticate(username=…)`, а
`ModelBackend` шукає по **`USERNAME_FIELD`** — у нас це `email` (розділ
1.7). Тому `admin@example.com` входить, а `admin` — ні. Щоб allauth
знав про це явно:

```python
ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*', 'password2*']
```

Перевірено (`override_settings`, у проєкт не записано): реєстрація лише
з email → 302, allauth **сам** заповнив `username = 'olena'` з
`olena@x.com`; вхід по email → 302.

**Пастка 2 — `LOGIN_URL = '/login/'` і allauth не збігаються.** Або
`LOGIN_URL = 'account_login'` (ім'я маршруту allauth, Django зробить
`reverse()`), або свій `/login/`. Ставити те, що зробить викладач.

**Пастка 3 — Google без ключів → 500.** Ключі додаються одним із двох
способів (не обома — інакше `MultipleObjectsReturned`):

1. адмінка → **Social applications** → Provider: Google, Client id,
   Secret key;
2. у `settings.py` через `SOCIALACCOUNT_PROVIDERS["google"]["APP"]`
   (розділ 5.6) — ключі з env.

У Google Cloud Console redirect URI:
`http://127.0.0.1:8013/accounts/google/login/callback/` (порт — наш).

### 7.1. Що мігрує allauth

Після додавання в `INSTALLED_APPS` — `python manage.py migrate`. Свої
моделі в нас не змінились, мігрують **застосунки allauth** (15 міграцій,
`makemigrations` не потрібен — міграції в пакеті):

| Застосунок | Міграцій | Таблиця | Що зберігає |
|---|---|---|---|
| `account` | 9 | `account_emailaddress` | email користувача(ів), `verified`, `primary` — у одного користувача може бути кілька |
| | | `account_emailconfirmation` | ключі підтвердження з листів |
| `socialaccount` | 6 | `socialaccount_socialapp` | **ключі провайдера** (Google: client id + secret) — те, чого бракує для 500 на `/accounts/google/login/` |
| | | `socialaccount_socialaccount` | зв'язок «наш `CustomUser` ↔ акаунт Google» (`uid` = `sub` з Google, `extra_data` — профіль) |
| | | `socialaccount_socialtoken` | access/refresh токени, якщо їх зберігати |

`google` (`providers.google`) власних таблиць не має — лише код.
Перевірити: `python manage.py showmigrations account socialaccount`.

---

## 8. За викладачем: новий проєкт `DjangoProject3`

Викладач **відкрив новий проєкт** `DjangoProject3` (застосунок
`test_lesson`, папка `templates/test_lesson/`, Django 5.2,
`pip install django-allauth` → 65.19.7). Імовірно, саме через розділ
1.4: модель користувача в старому проєкті з базою не замінити.

Повторено: `Урок 16/практика/DjangoProject3` (`startproject DjangoProject3 .`
+ `startapp test_lesson`).

**`settings.py` — що видно на скріні і що додано:**

```python
INSTALLED_APPS = [
    ...,
    'django.contrib.sites',           # потрібен для SITE_ID
    'test_lesson',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]
MIDDLEWARE = [..., 'allauth.account.middleware.AccountMiddleware']
TEMPLATES[0]['DIRS'] = [BASE_DIR / 'templates']

SITE_ID = 1
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',              # звичайний вхід, адмінка
    'allauth.account.auth_backends.AuthenticationBackend',    # вхід через allauth
]
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'
```

`urls.py`: `path('accounts/', include('allauth.urls'))`.

| Рядок | Навіщо |
|---|---|
| `SITE_ID = 1` | номер запису в таблиці `django_site` (фреймворк `django.contrib.sites`). Міграція `sites` сама створює запис №1 `example.com`. allauth прив'язує до сайту ключі Google (`SocialApp.sites`) і бере звідти домен для посилань у листах. Без `'django.contrib.sites'` в `INSTALLED_APPS` налаштування нічого не дає |
| `AUTHENTICATION_BACKENDS` | **список «перевіряльників»** пароля. `authenticate()` питає їх по черзі, поки хтось не впізнає користувача. `ModelBackend` — стандартний (по `USERNAME_FIELD`), allauth-бекенд — вхід по email/username за налаштуваннями allauth |
| `LOGOUT_REDIRECT_URL` | розділ 6 |

**`migrate` ще не запускали:** якщо в `test_lesson/models.py` буде
`CustomUser`, `AUTH_USER_MODEL` має бути в settings **до** першого
`migrate` (розділ 1.4). `check` — 0 проблем.

### 8.1. `test_lesson/models.py` викладача — розбір

**Код зі скріну:**

```python
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(models.AbstractUser):
    bio = models.TextField(max_length=500, blank=True, null=True)


class Article(models.Model):
    title = models.CharField(max_length=120)
    content = models.TextField()
    author = models.ForeignKey(User, on_delete=models.CASCADE)
```

У терміналі викладача — `python manage.py makemigration` і traceback.
Повторено в нашому `DjangoProject3` — **три помилки по черзі:**

| # | Помилка | Причина | Виправлення |
|---|---|---|---|
| 1 | `AttributeError: module 'django.db.models' has no attribute 'AbstractUser'` | `AbstractUser` живе в `django.contrib.auth.models`, а не в `django.db.models`. Імпорт у першому рядку правильний, але **не використаний** (жовтий ⚠1 у PyCharm) | `class User(AbstractUser):` |
| 2 | `Unknown command: 'makemigration'. Did you mean makemigrations?` | команда — у **множині** | `makemigrations` |
| 3 | `fields.E304 Reverse accessor 'Group.user_set' … clashes` (4 помилки) | без `AUTH_USER_MODEL` є **дві** моделі користувача — `auth.User` і `test_lesson.User`, обидві хочуть `Group.user_set` | `AUTH_USER_MODEL = 'test_lesson.User'` у settings **до** першого `migrate` |

**Звідки `fields.E304`.** `fields` — не змінна в коді, а **категорія
перевірки** Django («проблема з полями моделі»), `E304` — «конфлікт
зворотних імен». Поля — **успадковані**: `AbstractUser` ←
`PermissionsMixin` (`django/contrib/auth/models.py:336`):

```python
groups = models.ManyToManyField(Group, ..., related_name="user_set")
user_permissions = models.ManyToManyField(Permission, ..., related_name="user_set")
```

Без `AUTH_USER_MODEL` живі **дві** моделі — `auth.User` і
`test_lesson.User` — і обидві хочуть `Group.user_set` /
`Permission.user_set`: 2 поля × 2 моделі = 4 помилки. `AUTH_USER_MODEL`
«вимикає» `auth.User` (swapped) — конфлікт зникає. Порада з HINT
(`related_name`) формально лікує, але лишає дві таблиці користувачів.

Помилка 1 падає ще в `django.setup()`, тому до помилки 2 справа не
доходить: виправив одну — побачив наступну.

Після трьох виправлень: `check` — 0, `makemigrations` → `0001_initial`
(`Create model User`, `Create model Article`), `migrate` — OK (разом з
allauth і `sites`), `createsuperuser admin/admin` — OK (тут вхід по
`username`, `USERNAME_FIELD` не мінявся — тому стандартний менеджер
працює, на відміну від розділу 1.7). `Site` №1 — `example.com`.

**Ще дві речі — перевірено:**

| Що | Результат |
|---|---|
| `TextField(max_length=500)`, у модель записали 600 символів, `save()` | **збережено 600** — база не обмежує |
| `full_clean()` на тих 600 | **пройшов** — валідатора довжини в моделі немає |
| `ModelForm` з полем `bio`, 600 символів | `Ensure this value has at most 500 characters (it has 600).` |

Висновок: у `TextField` `max_length` діє **лише у формах** (і як
`maxlength` в HTML). Потрібне жорстке обмеження — `CharField(max_length=500)`.
`null=True` на текстовому полі Django не радить: з'являються два
«порожні» значення — `None` і `''`. Для тексту — лише `blank=True`.

**`ForeignKey(User, …)`** працює (модель в тому ж файлі), але
рекомендовано `settings.AUTH_USER_MODEL` (розділ 1.5) — тоді `Article`
не залежить від того, де лежить модель користувача.

Ім'я класу `User` — дозволене (інший застосунок, інша таблиця
`test_lesson_user`), але плутає з `django.contrib.auth.models.User`:
імпорт «не того» `User` — `AttributeError: Manager isn't available;
'auth.User' has been swapped` (розділ 1.3).

---

## 9. За викладачем: третій проєкт — `core11` + застосунок `blog`

Викладач почав ще раз: проєкт `core11`, застосунок `blog`,
`pip install django-allauth` (65.19.7). Повторено:
`Урок 16/практика/core11`.

`core11/urls.py` (зі скріну):

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),   # вхід/реєстрація/вихід allauth
    path('', include('blog.urls')),               # головна — блог
]
```

`include('allauth.urls')` — модуль у `site-packages` (підказка PyCharm:
«Scope: Non-Project Files»), тобто **готовий набір маршрутів** allauth:
`accounts/login/`, `signup/`, `logout/`, `password/reset/`,
`google/login/`… (розділ 7). Порядок: `''` з `include` останнім — щоб
не перехоплював нічого зайвого (Django бере **перший** збіг).

`settings.py` — як у розділі 8 (`sites`, `SITE_ID = 1`, allauth +
`AccountMiddleware`, `AUTHENTICATION_BACKENDS`, редиректи,
`DIRS = [BASE_DIR / 'templates']`). `blog/urls.py` — поки
`urlpatterns = []` (у викладача файл є, вміст не видно). `check` — 0.
`migrate` — **ще ні**: чекаємо `blog/models.py`.

### 9.1. `blog/views.py` — `ArticleListView`

**Зі скріну:**

```python
from django.views.generic import ListView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from .models import Article
from django.shortcuts import render


class ArticleListView(ListView):
    model = Article
    template_name = 'blog/article_list.html'
```

Повторено в `core11`: `blog/urls.py` → `path('', ArticleListView.as_view(),
name='article_list')`, шаблон `templates/blog/article_list.html`
(`{% for article in object_list %}`). Модель `Article` поки **вгадана**
(як у `DjangoProject3`: `title`, `content`, `author` →
`settings.AUTH_USER_MODEL`) — моделі викладача на скріні ще не було.

**Жовтий ⚠7 у PyCharm** — невикористані імпорти. `pyflakes`
підтверджує 6: `CreateView`, `UpdateView`, `LoginRequiredMixin`,
`UserPassesTestMixin`, `reverse_lazy`, `render`. Це **план** уроку:
імпорти знадобляться в наступних view:

| Імпорт | Для чого буде |
|---|---|
| `CreateView` + `LoginRequiredMixin` | створити статтю може лише залогінений; автор — `form.instance.author = self.request.user` у `form_valid` (урок 14) |
| `UpdateView` + `UserPassesTestMixin` | редагувати може лише **автор**: `test_func()` повертає `self.get_object().author == self.request.user` |
| `reverse_lazy` | `success_url` на рівні класу (урок 13: `reverse` там ще не працює) |

`template_name = 'blog/article_list.html'` — збігається з тим, що
`ListView` і так шукає за замовчуванням (`<app>/<model>_list.html`),
тож рядок можна не писати.

### 9.2. `ArticleCreateView` і `ArticleUpdateView` — хто що може

**Зі скріну** (рядок 15 закритий підказкою — там `model = Article`):

```python
class ArticleCreateView(LoginRequiredMixin, CreateView):
    model = Article
    fields = ['title', 'content']
    template_name = 'blog/article_form.html'
    success_url = reverse_lazy('article_list')

    def form_valid(self, form):
        form.instance.author = self.request.user      # автора ставить сервер, не форма
        return super().form_valid(form)


class ArticleUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Article
    fields = ['title', 'content']
    template_name = 'blog/article_form.html'
    success_url = reverse_lazy('article_list')

    def test_func(self):
        article = self.get_object()
        return self.request.user == article.author    # True — пускаємо, False — 403
```

Повторено в `core11`. Маршрути (`blog/urls.py`): `create/` →
`article_create`, `<int:pk>/edit/` → `article_update`. Шаблон
`templates/blog/article_form.html` — `{% csrf_token %}` + `{{ form.as_p }}`.
У `article_list.html` додано: «Увійти / Реєстрація» для аноніма (url
`account_login`, `account_signup` — імена маршрутів allauth), «Вийти»
**POST-формою** (`account_logout`), «Редагувати» лише біля **своїх**
статей (`{% if user == article.author %}`).

**Автентифікація ≠ авторизація — у двох міксинах:**

| Міксин | Питання | Не пройшов |
|---|---|---|
| `LoginRequiredMixin` | **хто ти?** (залогінений?) | 302 на сторінку входу |
| `UserPassesTestMixin` | **чи можна тобі?** (`test_func()`) | анонім — 302 на вхід; залогінений — **403** |

**Перевірено прогоном** (`admin` — автор, `petro` — інший користувач):

| Хто | Запит | Результат |
|---|---|---|
| анонім | `GET /create/` | 302 → `/accounts/login/?next=/create/` |
| admin | `POST /create/` | 302 → `/`, автор — `admin` |
| admin | `POST /create/` з підкинутим `author=petro` | автор все одно `admin` — поля `author` немає у `fields`, а `form_valid` ставить своє (захист від mass assignment, розділ 2.1 п. 14) |
| анонім | `GET /1/edit/` | 302 на вхід (спрацював `LoginRequiredMixin` — він **лівіше**) |
| petro | `GET /1/edit/` (чужа) | **403** `PermissionDenied` |
| petro | `POST /1/edit/` (спроба змінити) | **403**, заголовок не змінився |
| admin | `GET /1/edit/` (своя) | 200 |
| admin | `POST /1/edit/` | 302 → `/`, збережено |
| petro | `GET /999/edit/` | **404** — `get_object()` у `test_func` не знайшов |
| анонім | `GET /999/edit/` | 302 на вхід — до `test_func` не дійшло |
| анонім / admin | `GET /` | «Увійти» без «Редагувати» / «Редагувати» біля своїх |

`LOGIN_URL` у `core11` не задано — працює стандартний
`/accounts/login/`, і він якраз збігається з allauth.

**Що помітити:**

- **Порядок міксинів** — `LoginRequiredMixin` першим. Без нього
  `UserPassesTestMixin` теж відправить аноніма на вхід (для аноніма
  `handle_no_permission()` робить redirect, а 403 — лише залогіненому),
  але **спершу** виконає `test_func()` із запитом у базу: на `/999/edit/`
  анонім отримав би 404 замість сторінки входу. З `LoginRequiredMixin`
  анонім відсівається одразу, без запиту.
- **`get_object()` двічі**: у `test_func` і всередині `UpdateView` →
  **2** `SELECT` статті на один запит (перевірено). Для уроку не страшно;
  альтернатива — фільтр у `get_queryset()`
  (`Article.objects.filter(author=self.request.user)`): чужа стаття тоді
  дає **404** замість 403 і не розкриває, що вона існує (IDOR,
  розділ 2.1 п. 9; наш `OwnerQuerysetMixin` з уроку 14).
- **Ховати кнопку в шаблоні — не захист.** `{% if user == article.author %}`
  лише прибирає посилання; захищає `test_func` (petro з прямим URL
  отримав 403).
- `render` у `views.py` так і лишився невикористаним (`pyflakes`).

### 9.3. `article_list.html` викладача — «Welcome» і вихід

**Скрін (рядок 3 ще в процесі набору):**

```django
<h1>Article List</h1>
{% if user.is_authenticated %}
    Welcome, {{ user.username }}! Logout: {% url 'account' %} user.username }}.
{% endif %}
```

`user` у шаблоні — від context processor `auth` (розділ 0.7c), у view
його не передавали.

**Перевірено — як є і по кроках:**

| Варіант рядка 3 | Результат |
|---|---|
| `{% url 'account' %}` | **`NoReverseMatch: Reverse for 'account' not found`** — сторінка падає. Ім'я маршруту allauth — `account_logout` |
| `{% url 'account_logout' %} user.username }}.` | `Welcome, admin! Logout: /accounts/logout/ user.username }}.` — `{% url %}` друкує **адресу як текст**, не посилання; хвіст `user.username }}.` без `{{` виводиться **буквально** |
| `<a href="{% url 'account_logout' %}">Logout</a>` | `Welcome, admin! <a href='/accounts/logout/'>Logout</a>` ✅ посилання |

**Вихід в allauth — GET чи POST (перевірено):**

| Запит | Результат |
|---|---|
| `GET /accounts/logout/` залогіненим (клік по посиланню) | **200** — сторінка «Ви впевнені, що хочете вийти?» з POST-формою; **досі залогінений** |
| `POST /accounts/logout/` | **302** на `/` (`LOGOUT_REDIRECT_URL`), сесію знищено |

Чому так: вихід через GET — це CSRF-дірка (чужий сайт вставить
`<img src="…/accounts/logout/">` і розлогінить вас). Тому allauth за
замовчуванням на GET лише **питає**, а виходить на POST
(`ACCOUNT_LOGOUT_ON_GET = False`). Стандартний `LogoutView` Django з 5.0
GET взагалі не приймає (405). Кнопка «вийти одним кліком» — форма:

```django
<form method="post" action="{% url 'account_logout' %}">
    {% csrf_token %}
    <button type="submit">Logout</button>
</form>
```

Імена маршрутів allauth для шаблонів: `account_login`, `account_logout`,
`account_signup`, `account_reset_password`, `account_change_password`,
`account_email`; Google — `{% load socialaccount %}{% provider_login_url 'google' %}`.

У нашому `core11/templates/blog/article_list.html` — розширена версія
(розділ 9.2): «Увійти/Реєстрація» для аноніма, вихід POST-формою,
«Редагувати» біля своїх статей.

### 9.4. Як подивитися `core11` у браузері

```powershell
cd "D:\PY\Урок 16\практика\core11"
D:\PY\.venv\Scripts\activate
python manage.py runserver 127.0.0.1:8016
```

http://127.0.0.1:8016/ — облікові записи: `admin` / `admin`
(суперкористувач, автор «Перша стаття admin»), `petro` / `petro12345`
(автор «Стаття Петра»).

| Крок | Що побачите |
|---|---|
| `/` анонімом | «Увійти · Реєстрація», без «Редагувати» |
| `/create/` анонімом | 302 → `/accounts/login/?next=/create/` |
| вхід `admin` | повернення на `/create/`, автор ставиться сам |
| `/` під `admin` | «Редагувати» лише біля статей admin |
| `/2/edit/` під `admin` (стаття Петра) | **403 Forbidden** |
| кнопка «Вийти» | вихід одразу (POST) |
| `/accounts/logout/` адресою | allauth питає «Are you sure?» (GET) |
| реєстрація | лист підтвердження — у консолі сервера |
| `/admin/` | адмінка |

Сторінки allauth — англійською і без стилів (`LANGUAGE_CODE = 'en-us'`,
як у викладача).
