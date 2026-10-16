# Урок 17 — Дебагінг, оптимізація та middleware

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 16 — авторизація та безпека

### 0.1. Два питання на кожній сторінці

| Питання | Термін | Хто відповідає в Django | Не пройшов |
|---|---|---|---|
| **хто ти?** | автентифікація | сесія + `AuthenticationMiddleware` → `request.user` | анонім (`AnonymousUser`) |
| **що тобі можна?** | авторизація | `LoginRequiredMixin`, `UserPassesTestMixin.test_func`, права | 302 на вхід / **403** |

У 1С це вхід під користувачем (автентифікація) і роль + RLS
(авторизація). Відмінність: у 1С права перевіряє платформа, а в Django
**кожну view закриваємо явно**.

### 0.2. Як сайт пам'ятає, що ви увійшли

HTTP не має пам'яті. Після `login()` Django записує сесію в таблицю
`django_session`, а браузеру віддає cookie `sessionid` (номерок). На
кожен запит:

```
cookie sessionid → SessionMiddleware → request.session
                → AuthenticationMiddleware → request.user (ліниво, SELECT з auth_user)
```

Тому порядок у `MIDDLEWARE`: `Session` **до** `Auth` (інакше
`ImproperlyConfigured`). Пароль у базі — хеш `pbkdf2_sha256$1500000$…`,
~470 мс CPU на перевірку.

### 0.3. Своя модель користувача

```python
class CustomUser(AbstractUser):
    email = models.EmailField(unique=True)
    USERNAME_FIELD = "email"
    objects = CustomUserManager()

AUTH_USER_MODEL = "users.CustomUser"     # settings.py — ДО першого migrate
```

- посилатися — `settings.AUTH_USER_MODEL` (моделі), `get_user_model()`
  (код), `{{ user }}` (шаблон);
- заміна в проєкті з даними → `InconsistentMigrationHistory`;
- вхід по email потребує свого менеджера (`createsuperuser` без нього —
  `TypeError: missing username`) і `add_fieldsets` в адмінці.

### 0.4. Охоронець і контролер — `core11`

```python
class ArticleUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    def test_func(self):
        return self.request.user == self.get_object().author
```

- `LoginRequiredMixin` — **першим**: аноніма відсіює до запиту в базу;
- `form_valid` ставить `author = self.request.user`: поля автора у формі
  немає (mass assignment);
- сховати кнопку в шаблоні ≠ захист; petro прямою адресою отримав 403.

### 0.5. Атаки і що робить Django

| Атака | Захист |
|---|---|
| CSRF | `CsrfViewMiddleware` + `{% csrf_token %}` → без токена 403 |
| XSS | автоекранування `{{ }}`; дірки — `\|safe`, `mark_safe`, `javascript:`, атрибут без лапок |
| SQL-ін'єкція | ORM; ніколи f-рядок у `raw()` |
| clickjacking | `X-Frame-Options: DENY` |
| brute force | **немає** з коробки (20 невдалих спроб — жодного блокування) |
| IDOR | фільтр по власнику в `get_queryset()` |
| витік через `DEBUG` | `DEBUG=False`, `check --deploy` |

### 0.6. Middleware — вже бачили

Клас, через який іде **кожен** запит і **кожна** відповідь (цибуля:
вниз до view, назад вгору). Стандартні 7 + `AccountMiddleware` allauth.
Шаблон свого:

```python
class TimingMiddleware:
    def __init__(self, get_response):      # раз при старті
        self.get_response = get_response

    def __call__(self, request):           # на кожен запит
        response = self.get_response(request)
        return response                    # обов'язково повернути
```

### 0.7. Allauth і OAuth — одним рядком

`allauth` — готові вхід/реєстрація/вихід (`account_login`,
`account_logout`…); вихід лише **POST** (на GET — «Are you sure?»).
OAuth — Google видає нам **довіреність** (токен) замість пароля;
`code` міняється на токен на сервері з `client_secret`.

### 0.8. Питання для самоперевірки

1. Чим **302** від `LoginRequiredMixin` відрізняється від **403** від
   `UserPassesTestMixin`? Чому `LoginRequiredMixin` ставлять лівіше?
2. Ви сховали «Видалити» через `{% if article.author == user %}`. Цього
   досить? Чому?
3. Як сервер на **другому** запиті знає, що ви увійшли?
4. Чому `AUTH_USER_MODEL` міняють лише до першого `migrate`?
5. Чому вихід — POST-форма, а не посилання?
6. Що зламається, якщо поставити `AuthenticationMiddleware` вище
   `SessionMiddleware`? А якщо прибрати `CsrfViewMiddleware`?
7. Що поверне `|safe` на тексті коментаря користувача і чому це дірка?

### 0.9. Місток до уроку 17 — `core11` під лупою

Досі ми перевіряли, **чи працює** сторінка. Урок 17 — про те, **що
відбувається всередині** (дебагінг) і **скільки це коштує**
(оптимізація). Заміряно на `core11` (Django 6.1.1, SQLite, `DEBUG=True`,
тест-клієнт + `CaptureQueriesContext`; тимчасові статті — у транзакції з
відкатом, база не змінилась):

| Сторінка | SQL-запитів | Що всередині |
|---|---|---|
| `/` анонім, 2 статті | **3** | 1 — список статей, по 1 на **автора кожної** статті |
| `/` admin, 2 статті | 5 | + сесія + `request.user` |
| `/` анонім, **52** статті | **53** | N+1: `{{ article.author }}` у циклі = окремий `SELECT` з `auth_user` на кожну статтю |
| `/` admin, 52 статті | 55 | 53 запити до `auth_user`, усі однакові |
| `/` admin, 52, `select_related("author")` | **3** | сесія + user + один `JOIN` |
| `/3/edit/` admin | **5** | сесія, user, **стаття**, **автор**, **стаття ще раз** |

Звідки 5 на редагуванні:

- `test_func` викликає `self.get_object()` — перший `SELECT` статті;
- `article.author` — окремий `SELECT` з `auth_user` (FK ліниво);
- `UpdateView.get()` сам знову викликає `get_object()` — другий
  `SELECT` статті.

Те саме дешевше: `return self.get_object().author_id ==
self.request.user.pk` — `author_id` уже лежить у рядку статті, запит до
`auth_user` не потрібен.

**`DEBUG=True` проти `DEBUG=False`** (перевірено, `override_settings`):

| Що | `DEBUG=True` | `DEBUG=False` |
|---|---|---|
| `/nope/` (404) | 3202 байти, сторінка зі **списком усіх URL** (`URLconf`) | 179 байт, коротке «Not Found» |
| порожній `ALLOWED_HOSTS` | пускає `127.0.0.1`/`localhost` | **400** на будь-який хост |

Тобто жовта сторінка помилки — інструмент **розробника**, на проді її
вимикають, і тоді налагоджувати можна лише через **логи**.

Що з цього — теми уроку 17:

- **дебагінг** — жовта сторінка `DEBUG`, `print` проти `logging`
  (`LOGGING` уже налаштовували в уроці 14: `user_actions.log`),
  `breakpoint()`/`pdb`, дебагер PyCharm (точки зупинки),
  `django-debug-toolbar` (у venv **не встановлено**: є лише Django 6.1.1 і
  allauth 65.19.7);
- **оптимізація** — N+1 і `select_related`/`prefetch_related` (уроки 9,
  11), `only`/`defer`, `count()`/`exists()`, індекси, кеш;
  вимірювання — `connection.queries`, `CaptureQueriesContext`,
  `assertNumQueries` у тестах;
- **middleware** — свій клас (шаблон з 0.6): таймер запиту, лічильник
  SQL, логування; `process_view`/`process_exception`.

У 1С аналоги: дебагер Конфігуратора (точки зупинки) — те саме, що
дебагер PyCharm; **замір продуктивності** — `CaptureQueriesContext` /
debug-toolbar; **технологічний журнал** — `LOGGING`; запит у циклі
(N+1) — класична помилка і в 1С, лікується одним запитом з `JOIN`.

---

## 1. Що таке дебагінг

**Дебагінг** (debugging, налагодження) — пошук і виправлення помилок у
програмі: з'ясувати, **де** і **чому** програма робить не те, що
задумано.

**Звідки слово.** *Bug* — жук. 9 вересня 1947 року в комп'ютері
Harvard Mark II знайшли міль, що застрягла в реле, і вклеїли її в
журнал з підписом «first actual case of bug being found». Помилки
називали «багами» й раніше, але з того часу прижилося: **баг** — помилка,
**дебаг** — «виловлювання жуків».

### 1.1. П'ять кроків

| # | Крок | Приклад |
|---|---|---|
| 1 | **симптом** | «500 при збереженні», «сторінка вантажиться 3 с» |
| 2 | **відтворити** | точні кроки, після яких помилка повторюється |
| 3 | **знайти місце** | подивитися, що **насправді** лежить у змінних і що виконується |
| 4 | **зрозуміти причину** | не «де впало», а «чому» |
| 5 | **виправити й перевірити** | помилка зникла і нічого іншого не зламалося |

Найважчий — крок 3: програма — «чорна скринька», і всі інструменти
налагодження — способи в неї зазирнути.

**Пастка новачка:** міняти код навмання («а раптом запрацює») — це не
налагодження. Спочатку **подивитися**, що відбувається (значення,
запити, стек), потім виправляти.

### 1.2. Як у 1С

| 1С | Python / Django |
|---|---|
| налагоджувач Конфігуратора, **точка зупинки** (F9) | точка зупинки в PyCharm (клік ліворуч від рядка), запуск через 🐞 Debug |
| F10 / F11, «Табло», обчислити вираз | Step Over / Step Into, вікно **Variables**, Evaluate Expression |
| `Сообщить(Перем)` | `print(variable)` |
| технологічний журнал, журнал реєстрації | `logging` → файл (`user_actions.log`, урок 14) |
| замір продуктивності | `CaptureQueriesContext`, `django-debug-toolbar` |
| вікно помилки зі стеком викликів | жовта сторінка Django при `DEBUG=True` (traceback) |

Відмінність: Django — веб. Помилка стається **на сервері**, користувач
бачить лише «500», тому все, що треба знати про помилку, шукаємо в
консолі `runserver`, у логах або в traceback.

### 1.3. Інструменти — від простого до потужного

| Інструмент | Що дає | Мінус |
|---|---|---|
| **traceback** (жовта сторінка при `DEBUG=True`) | тип помилки, рядок, змінні кожного кадру | лише при `DEBUG=True`, на проді вимкнено |
| `print()` | швидко подивитися значення | друкує в консоль сервера, не в браузер; забувають прибрати |
| `logging` | рівні DEBUG/INFO/WARNING/ERROR, час, файл | треба налаштувати `LOGGING` |
| `breakpoint()` (`pdb`) | зупинка на рядку; `p x` — показати, `n` — наступний рядок, `c` — далі, `q` — вийти | лише в консолі, сервер стоїть, поки ви дивитеся |
| дебагер PyCharm | те саме кнопками, всі змінні у вікні | треба запускати сервер через Debug |
| `django-debug-toolbar` | панель на сторінці: SQL-запити, час, шаблони, контекст | окремий пакет (у venv **не встановлено**) |

**Як читати traceback:** **знизу вгору**. Останній рядок — **що**
зламалося (`AttributeError: 'NoneType' object has no attribute
'title'`), над ним — **де** (файл і рядок), ще вище — хто кого викликав.
Шукати перший знизу кадр зі **свого** коду, а не з `site-packages`.

### 1.4. Приклад — ми вже налагоджували `core11` (розділ 0.9)

1. **Симптом:** на головній 52 статті, а запитів до бази — **53**.
2. **Відтворити:** тест-клієнт + `CaptureQueriesContext` → стабільно 53.
3. **Знайти місце:** 53 однакові `SELECT … FROM auth_user` — це
   `{{ article.author }}` у циклі шаблону.
4. **Причина:** `ForeignKey` вантажиться ліниво — окремий запит на кожну
   статтю (N+1).
5. **Виправлення:** `select_related("author")` → **3** запити.

Помилка тут не в результаті (сторінка правильна), а в **ціні**. Тому
дебагінг і оптимізація — в одному уроці.

---

## 2. Інструменти дебагінгу

### 2.1. Схема обробки запиту

```
Браузер
  │  GET /3/edit/  (+ cookie sessionid)
  ▼
Вебсервер (runserver / gunicorn за nginx)
  │  WSGIHandler: із сирого HTTP робить об'єкт request
  │  сигнал request_started
  ▼
┌──────────── MIDDLEWARE, прохід ВНИЗ (__call__ «ДО») ───────────┐
│ Security → Session → Common → Csrf → Auth → Messages → XFrame  │
│   (Session: номерок → request.session; Auth: request.user)     │
└────────────────────────────────────────────────────────────────┘
  ▼
URL-резолвер (ROOT_URLCONF → include → path)
  │  знайшов → функція view + kwargs (pk=3)
  │  не знайшов → 404 (далі вниз не йдемо)
  ▼
process_view усіх middleware, згори вниз
  │  Csrf перевіряє токен саме тут → може одразу повернути 403
  ▼
VIEW
  │  CBV: as_view() → setup → dispatch → get/post
  │  ORM ⇄ база даних
  │  контекст + context processors → шаблон
  │  помилка? → process_exception знизу вгору → 500
  ▼
process_template_response знизу вгору (лише для TemplateResponse — усі CBV)
  ▼
┌──────────── MIDDLEWARE, прохід ВГОРУ (__call__ «ПІСЛЯ») ───────┐
│ XFrame → Messages → Auth → Csrf → Common → Session → Security  │
│   (XFrame чіпляє X-Frame-Options, Session зберігає сесію)      │
└────────────────────────────────────────────────────────────────┘
  ▼
сигнал request_finished (Django закриває з'єднання з БД)
  ▼
Браузер отримує відповідь (HTML + заголовки + cookie)
```

Middleware — **цибуля**: запит іде шарами ззовні всередину, відповідь —
зсередини назовні. Хто першим зустрів запит, той останнім віддає
відповідь.

**Перевірено на `core11`** — два middleware-«стежі»: `Outer` першим у
`MIDDLEWARE`, `Inner` останнім (`override_settings`, тест-клієнт):

| Запит | Що надрукували | Висновок |
|---|---|---|
| `GET /hello/` (FBV) → 200 | `Outer ДО`, `Inner ДО`, `Outer process_view`, `Inner process_view`, VIEW, `Inner ПІСЛЯ`, `Outer ПІСЛЯ` | спершу **всі** «ДО», потім URL, потім **всі** `process_view` |
| `GET /` (`ArticleListView`) → 200 | + `Inner process_template_response`, `Outer process_template_response` між VIEW і «ПІСЛЯ» | CBV повертає «недопечений» `TemplateResponse`; ім'я у `process_view` — `view` (обгортка `as_view()`, урок 13) |
| `GET /boom/` (`raise ValueError`) → 500 | VIEW, `Inner process_exception`, `Outer process_exception`, обидва «ПІСЛЯ (500)» | виняток **не пролітає** крізь middleware: Django робить з нього відповідь 500, зовнішні шари бачать звичайний `response` |
| `GET /nope/` → 404 | лише «ДО» і «ПІСЛЯ (404)» | ні `process_view`, ні view, ні `process_exception` — резолвер нічого не знайшов |
| `POST /hello/` без CSRF → 403 | `Outer process_view`, далі одразу `Inner ПІСЛЯ (403)` | `CsrfViewMiddleware.process_view` повернув 403 — `Inner.process_view` і view **пропущені**, прохід угору — повний |

**Правило:** middleware, який сам повернув відповідь, обриває шлях
**вниз**, але прохід **вгору** виконується повністю. Так працюють 403
від Csrf, 301 від `CommonMiddleware` (`APPEND_SLASH`), 400 від
`ALLOWED_HOSTS`.

**П'ять «гачків» middleware:**

| Метод | Коли | Напрямок | Повернув відповідь → |
|---|---|---|---|
| `__call__` до `get_response` | одразу, URL ще невідомий | вниз | далі не йдемо |
| `process_view(request, view_func, args, kwargs)` | URL знайдено, view ще не викликана | вниз | view не викликається (так робить CSRF) |
| `process_exception(request, exception)` | view впала | вгору | ця відповідь замість 500 |
| `process_template_response(request, response)` | view повернула `TemplateResponse` | вгору | можна змінити шаблон/контекст |
| `__call__` після `get_response` | відповідь готова | вгору | заголовки, замір часу |

Де тут дебагінг: таймер запиту, лічильник SQL, `django-debug-toolbar` —
усе це middleware навколо `get_response`; логувати 500 —
`process_exception`.

У 1С схоже на HTTP-сервіс із ланцюжком обробників перед ним: middleware
— як **підписки на події** «ПередВиконанням» (прохід вниз) і
«ПісляВиконання» (прохід угору), `process_exception` — спільне
`Попытка … Исключение` навколо всіх методів.

### 2.2. Traceback — як читати

**Traceback** («слід викликів») — звіт Python про помилку: **яка**
помилка і **яким ланцюжком викликів** програма до неї дійшла. У 1С —
вікно помилки з кнопкою «Подробно» і стек викликів у налагоджувачі.

**Приклад 1 — опечатка в полі** (`core11`, тимчасова view):

```
Traceback (most recent call last):                                ← «останній виклик — унизу»
  File "...\django\core\handlers\exception.py", line 56, in inner ┐ код Django
  File "...\django\core\handlers\base.py", line 199, in _get_response ┘
  File "views.py", line 24, in detail                             ← наша view
    return article_title(article)                                   викликала функцію
           ^^^^^^^^^^^^^^^^^^^^^^
  File "views.py", line 19, in article_title                      ← тут упало
    return article.titel.upper()
           ^^^^^^^^^^^^^
AttributeError: 'Article' object has no attribute 'titel'. Did you mean: 'title'?
```

Читаємо **знизу вгору**:

1. **Останній рядок — ЩО:** тип (`AttributeError`) і повідомлення.
   Python 3.12 ще й підказує `Did you mean: 'title'?`.
2. **Кадр над ним — ДЕ:** файл, рядок, функція; `^^^^` підкреслює точне
   місце в рядку.
3. **Вище — ХТО ВИКЛИКАВ:** Django → `detail` → `article_title`.
4. **Шукати перший знизу кадр зі СВОГО коду.** Рядки з
   `site-packages\django` — «коридор» Django; помилка майже ніколи не в
   ньому, а в тому, що ми йому передали.

Кожен блок `File … line … in …` — **кадр** (frame), один рівень
вкладеності викликів.

**Приклад 2 — помилка всередині Django, винні ми:**

```
  File "views.py", line 23, in detail                ← останній НАШ кадр — дивимося сюди
    article = Article.objects.get(pk=pk)
  File "...\django\db\models\manager.py", line 87, in manager_method
  File "...\django\db\models\query.py", line 722, in get
    raise self.model.DoesNotExist(
blog.models.Article.DoesNotExist: Article matching query does not exist.
```

Запросили статтю №999, якої немає. **Важливо:** користувач отримав
**500**, хоча чесна відповідь — **404**. Ліки — `get_object_or_404(Article,
pk=pk)`; у `DetailView`/`UpdateView` це вже зроблено.

**Приклад 3 — дві помилки поспіль:**

```
  File "views.py", line 29, in price
    return int("abc")
ValueError: invalid literal for int() with base 10: 'abc'     ← перша (причина)

During handling of the above exception, another exception occurred:

  File "views.py", line 31, in price
    raise KeyError("price")
KeyError: 'price'                                              ← друга (наслідок)
```

«During handling of the above exception…» — поки обробляли першу (в
`except`), сталася друга. Справжня причина — **верхній** блок. З
`raise … from err` фраза інша: «The above exception was the direct
cause…».

**Де видно traceback:**

| Де | Коли |
|---|---|
| **жовта сторінка** в браузері | `DEBUG=True`; у кожного кадру — **Local vars** (значення змінних у момент помилки); ~55 КБ HTML |
| консоль `runserver` | завжди: `Internal Server Error: /tb/3/` + traceback |
| логи | на проді (`DEBUG=False`) користувач бачить «Server Error (500)», traceback — лише в журналі → `LOGGING` обов'язковий |

**Часті помилки:**

| Останній рядок | Зазвичай означає |
|---|---|
| `AttributeError: … has no attribute 'x'` | опечатка в полі/методі або об'єкт — `None` |
| `NameError: name 'x' is not defined` | забули імпорт / опечатка в змінній |
| `TypeError: … missing 1 required positional argument` | не передали аргумент (`request`, `pk`) |
| `KeyError: 'x'` | ключа немає (`request.POST['x']` → `.get('x')`) |
| `Model.DoesNotExist` | `.get()` нічого не знайшов → `get_object_or_404` |
| `MultipleObjectsReturned` | `.get()` знайшов більше одного |
| `IntegrityError: UNIQUE constraint failed` | дубль в унікальному полі |
| `TemplateDoesNotExist` | хибний шлях до шаблону / немає `DIRS` |
| `NoReverseMatch` | хибне ім'я в `{% url %}` / `reverse()` |

Відмінність від 1С: там найважливіше зазвичай угорі, у Python — **внизу**
(«most recent call last»).

### 2.3. `python manage.py shell`

Python-консоль, у якій Django **вже запущений**: налаштування
завантажені, база підключена, моделі доступні. ORM-запит пишемо рядок за
рядком і одразу бачимо результат — без view, URL і браузера. У 1С —
консоль запитів + «Вычислить выражение».

Чому не просто `python`: там `from blog.models import Article` впаде —
Django не знає, який `settings.py` брати. `manage.py shell` сам ставить
`DJANGO_SETTINGS_MODULE` і викликає `django.setup()` (як свої команди
`manage.py` в уроці 12).

```powershell
cd "D:\PY\Урок 16\практика\core11"
D:\PY\.venv\Scripts\activate
python manage.py shell
```

Вихід — `exit()` або `Ctrl+Z`, Enter (Windows).

**Нове в Django 5.2+ — автоімпорт.** Перевірено (`core11`, Django 6.1.1):

```
19 objects imported automatically (use -v 2 for details).
```

З `-v 2` видно список: `Article`, `User`, `Group`, `Permission`,
`Session`, `LogEntry`, моделі allauth і `sites`, а також `settings`,
`connection`, `reset_queries`, `models`, `functions`, `timezone`. Старі
підручники (до 5.2) пишуть імпорти руками — тепер не треба.

**N+1 прямо в shell** (прогін на `core11`):

```python
>>> Article.objects.count()
2
>>> list(User.objects.values_list('username', flat=True))
['admin', 'petro']

>>> reset_queries()
>>> arts = list(Article.objects.all())
>>> [a.author.username for a in arts]
>>> len(connection.queries)
3                                    # 1 + по одному на автора — N+1

>>> reset_queries()
>>> arts = list(Article.objects.select_related('author'))
>>> [a.author.username for a in arts]
>>> len(connection.queries)
1                                    # один INNER JOIN auth_user
```

`connection.queries` пише запити **лише при `DEBUG=True`**.

| Задача | Код |
|---|---|
| SQL без виконання | `print(Article.objects.filter(title__contains="а").query)` |
| створити запис | `Article.objects.create(title="Тест", content="…", author=User.objects.get(username="admin"))` |
| змінити пароль | `u = User.objects.get(username="petro"); u.set_password("new"); u.save()` |
| перевірити пароль | `u.check_password("petro12345")` → `True` |
| налаштування | `settings.DEBUG`, `settings.MIDDLEWARE` |
| час у поясі проєкту | `timezone.localtime()` |

| Команда | Що робить |
|---|---|
| `python manage.py shell` | звичайна консоль |
| `python manage.py shell -v 2` | показати автоімпорти |
| `python manage.py shell -c "print(Article.objects.count())"` | виконати рядок і вийти |
| `python manage.py shell --no-imports` | без автоімпортів |
| `python manage.py dbshell` | консоль **самої бази** (чистий SQL); для SQLite потрібен `sqlite3.exe` |

**Пастки:**

- зміни в shell — **справжні**: `create`/`delete`/`save` пишуть у робочу
  базу;
- змінили `models.py` — **перезапустіть** shell, стара модель лишається в
  пам'яті;
- **PowerShell + `|`**: `"…" | python manage.py shell` →
  `SyntaxError: invalid non-printable character U+FEFF` (PowerShell
  додає BOM на початок). Перевірено. Використовуйте `-c "…"` або
  інтерактивний режим;
- у PyCharm є своя консоль з Django і автодоповненням: Tools → Python or
  Debug Console.

### 2.4. Точки зупинки

**Точка зупинки** (breakpoint) — мітка на рядку, на якому програма
**завмирає**: можна подивитися всі змінні, виконати будь-який вираз і йти
далі по одному рядку. У 1С — F9 у Конфігураторі, «Табло», F10/F11.

#### Спосіб 1 — `breakpoint()` у коді (`pdb`)

```python
def detail(request, pk):
    article = Article.objects.get(pk=pk)
    breakpoint()                          # тут зупиниться
    title = article.title.upper()
    words = len(article.content.split())
    return HttpResponse(f"{title} {words}")
```

Браузер «зависає», а в **консолі `runserver`** з'являється `(Pdb)`.
**Живий прогін** (`core11`, `GET /bp/3/`, тимчасова view):

```
-> title = article.title.upper()          ← рядок ЩЕ НЕ виконано
(Pdb) p article
<Article: Перша стаття admin>
(Pdb) p article.title, article.author_id
('Перша стаття admin', 1)
(Pdb) pp request.GET
<QueryDict: {}>
(Pdb) n
-> words = len(article.content.split())
(Pdb) p title
'ПЕРША СТАТТЯ ADMIN'
(Pdb) c
STATUS 200 ПЕРША СТАТТЯ ADMIN 3
```

| Команда | Що робить | 1С |
|---|---|---|
| `l` | показати код навколо | — |
| `p x` / `pp x` | значення / гарно (словники) | «Табло» |
| `n` | наступний рядок, **не заходячи** у функції | F10 |
| `s` | **зайти** у функцію | F11 |
| `r` | вийти з функції | Shift+F11 |
| `c` | працювати до наступної точки | F5 |
| `w` | стек викликів | «Стек вызовов» |
| `u` / `d` | вгору / вниз по стеку | — |
| `q` | перервати програму | Shift+F5 |
| будь-який вираз | `article.title = "x"` | «Вычислить выражение» |

**Знахідка:** `w` на точці зупинки показав «цибулю» з розділу 2.1
зсередини: `base.py get_response → _middleware_chain`, далі **7 пар**
кадрів `exception.py inner` / `deprecation.py __call__` (стандартні
middleware), потім `allauth/account/middleware.py` (8-й,
`AccountMiddleware`), `_get_response → wrapped_callback` і наша
`detail()`. Кожен шар middleware — окремий кадр стека.

#### Спосіб 2 — PyCharm

1. Червона точка — клік ліворуч від номера рядка або `Ctrl+F8`.
2. Запуск **жуком 🐞** (Debug, `Shift+F9`), не зеленим ▶.
3. Відкрити сторінку — PyCharm виходить наперед, рядок підсвічено.
4. Унизу **Debugger**: Frames (стек) і Variables (змінні, розкриваються).

Django під налагодженням: **Professional** — готова конфігурація «Django
Server»; **Community** (без Django) — Run → Edit Configurations → **+
Python**, Script `manage.py`, Parameters `runserver 127.0.0.1:8016`,
Working directory — папка проєкту, інтерпретатор `D:\PY\.venv`.

#### Спосіб 3 — VS Code

Перевірено, що встановлено: розширення **Python** (2026.8), **Python
Debugger / debugpy** (2026.6), Pylance, Django (batisteo). Створено
`D:\PY\.vscode\launch.json` з двома конфігураціями:

```json
{
    "name": "Django: core11 (урок 16-17, :8016)",
    "type": "debugpy",
    "request": "launch",
    "python": "${workspaceFolder}/.venv/Scripts/python.exe",
    "program": "${workspaceFolder}/Урок 16/практика/core11/manage.py",
    "args": ["runserver", "127.0.0.1:8016"],
    "cwd": "${workspaceFolder}/Урок 16/практика/core11",
    "django": true,
    "justMyCode": true
}
```

Друга — `DjangoProject2` на `:8013`. `manage.py check` з `.venv` для
обох — 0 проблем.

| Рядок | Навіщо |
|---|---|
| `"type": "debugpy"` | налагоджувач Python (у старих статтях — `"python"`) |
| `"python"` | **який** venv — див. пастку нижче |
| `"program"` + `"args"` | те саме, що `python manage.py runserver …` |
| `"cwd"` | робоча папка = проєкт (там `db.sqlite3`) |
| `"django": true` | точки зупинки **в шаблонах `.html`** |
| `"justMyCode": true` | F11 не провалюється в код Django |

**Пастка, знайдена при перевірці:** у `.vscode/settings.json`
інтерпретатор — `.venv-1`. Там Django 6.1.1 є, а **allauth немає** →
`ModuleNotFoundError: No module named 'allauth'`. Тому `"python"` у
`launch.json` вказано явно на `.venv`.

Як користуватися: F9 на рядку → `Ctrl+Shift+D` → вибрати конфігурацію →
**F5** → відкрити сторінку. Ліворуч **Variables**, **Watch** (свої
вирази, як «Табло»), **Call Stack**, **Breakpoints**; унизу **Debug
Console** — «обчислити вираз».

#### Клавіші — порівняння

| Дія | VS Code | 1С | PyCharm |
|---|---|---|---|
| поставити точку | **F9** | F9 | Ctrl+F8 |
| запуск / продовжити | **F5** | F5 | Shift+F9 / F9 |
| крок без заходу | **F10** | F10 | F8 |
| крок із заходом | **F11** | F11 | F7 |
| вийти з функції | **Shift+F11** | Shift+F11 | Shift+F8 |
| зупинити | **Shift+F5** | Shift+F5 | Ctrl+F2 |
| обчислити | Debug Console | Shift+F9 | Alt+F8 |

У VS Code клавіші **як у 1С**. У PyCharm — інші: `Shift+F9` там —
**запуск налагодження**, а не «обчислити»; F9 — «продовжити», а не
«поставити точку».

#### Корисні прийоми

- **Умовна точка:** `article.pk == 3` — зупинка лише на потрібній статті.
  VS Code: правий клік → Add Conditional Breakpoint (Expression / Hit
  Count / **Logpoint**). PyCharm: правий клік по точці → Condition. У
  коді: `if article.pk == 3: breakpoint()`.
- **Logpoint** (VS Code) — не зупинятися, а надрукувати
  `Стаття {article.pk}` у Debug Console: `print`, який не треба писати в
  код і прибирати.
- **Зупинка на винятку:** VS Code — галочки Uncaught / Raised Exceptions
  у панелі Breakpoints; PyCharm — Python Exception Breakpoint. Як
  «Останавливаться по ошибке» в 1С.
- **Змінити значення на льоту:** `pdb` — `article.title = "тест"`; IDE —
  Set Value у Variables.
- **Точки в шаблонах:** VS Code з `"django": true` — безкоштовно; PyCharm
  — лише Professional; `pdb` — ні.

#### Пастки

| Пастка | Що буде |
|---|---|
| забули прибрати `breakpoint()` | на сервері запит зависне назавжди (консолі немає). Перед комітом — пошук `breakpoint` |
| браузер чекає, поки ви дивитеся | довго стояти — таймаут браузера / nginx |
| вимкнути всі `breakpoint()` разом | змінна оточення `PYTHONBREAKPOINT=0` |
| сервер уже запущено на тому ж порту | `Error: That port is already in use` |
| точка — сірий порожній кружок | файл не з того проєкту / сервер не через F5 / рядок не виконується на цьому URL |
| autoreload після збереження | поточна зупинка губиться; заважає — `"--noreload"` в `args` |
| `"justMyCode": true` | у `get_object()` Django через F11 не зайти — поставити `false` |

**Коли що:** глянути одне значення — `print`/логи; незрозуміло, чому
гілка `if` не спрацьовує, — точка зупинки; помилка лише на проді — тільки
логи; сторінка повільна — лічильники (`CaptureQueriesContext`,
debug-toolbar), не точка зупинки.

---

## 3. За викладачем: новий проєкт `ministore`

Викладач (PyCharm, Python 3.11, свій `.venv`) створив проєкт `ministore`
для тесту налагодження: `startproject`, `urls.py` — лише `admin/`,
`python manage.py migrate` — стандартні міграції `admin`, `auth`,
`contenttypes`, `sessions` (останні рядки: `auth.0012_alter_user_first_name_max_length`,
`sessions.0001_initial`).

Повторено: `Урок 17/практика/ministore` (`django-admin startproject
ministore .`, Django 6.1.1, `D:\PY\.venv`), `migrate` — той самий
вивід.

На скріні: панель **Django Structure** і конфігурація запуску
`dj ministore` з кнопками ▶ і 🐞 угорі — це **PyCharm Professional**
(розділ 2.4): Django-сервер запускається під налагоджувачем однією
кнопкою 🐞.

### 3.1. Застосунок `store` і модель `Category`

Зі скріну: викладач запустив сервер (`GET /` → 200, 12068 байт —
стартова сторінка з ракетою; `GET /favicon.ico` → 404, браузер сам
просить іконку — нормально). **У викладача Django 5.2.18**, у нас
6.1.1 — для цього уроку різниці немає.

Створено застосунок `store` (`startapp store`) і папку
`templates/store/`. У нас додано вручну: `'store'` в `INSTALLED_APPS`,
`DIRS = [BASE_DIR / 'templates']` (PyCharm Professional робить це сам,
коли створює проєкт із папкою шаблонів).

`store/models.py` (поки так, викладач ще пише):

```python
from django.db import models


class Category(models.Model):
    """Category model"""

    name = models.CharField(max_length=100, unique=True, verbose_name='Category Name')
    slug = models.SlugField(max_length=120, unique=True, verbose_name='Category Slug')
    description = models.TextField(blank=True, verbose_name='Category Description')

    class Meta:
        ordering = ['name']
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Product(models.Model):
    """Product model"""
```

| Що | Навіщо |
|---|---|
| `unique=True` у `name` | дві категорії з однаковою назвою база не прийме (`IntegrityError`) |
| `SlugField` | адреса для URL: `/category/electronics/` замість `/category/3/`; лише латиниця, цифри, `-`, `_`; `unique` — щоб адреса вела на одну категорію |
| `max_length=120` у slug більше, ніж 100 у name | slug буває довшим за назву (транслітерація, `-2` для дублів) |
| `blank=True` в `description` | у формі/адмінці поле необов'язкове; `null` не треба — `TextField` зберігає порожній рядок `''` (урок 11) |
| `verbose_name` | підпис поля в адмінці та формах |
| `Meta.ordering = ['name']` | список за алфавітом **завжди** — і без `UnorderedObjectListWarning` у пагінації (урок 13). Ціна: `ORDER BY` у кожному запиті |
| `verbose_name_plural = 'Categories'` | без нього адмінка напише «Categorys» |
| `__str__` | як об'єкт видно в адмінці, у `{{ category }}` і в випадних списках FK |

`Product` поки лише з docstring — вже валідна модель (лише `id`).


### 3.2. Модель `Product` — за викладачем

```python
class Product(models.Model):
    """Product model"""

    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='Category', related_name='products')
    name = models.CharField(max_length=100, unique=True, verbose_name='Product Name')
    slug = models.SlugField(max_length=120, unique=True, verbose_name='Product Slug')
    description = models.TextField(blank=True, verbose_name='Product Description')
    price = models.DecimalField(decimal_places=2, max_digits=10, verbose_name='Product Price')
```

Спершу поля було вгадано (`CASCADE`, `stock`, `is_available`, дати);
після скріну модель замінено на викладацьку. Даних ще не було, тому
`migrate store zero` → видалили `0001_initial.py` → `makemigrations` →
`migrate` — одна чиста міграція замість `0001` + `0002`.

| Поле | Навіщо |
|---|---|
| `ForeignKey(Category, PROTECT, related_name='products')` | товар належить категорії; зворотний доступ `category.products.all()`. **На цьому FK покажемо N+1** (`{{ product.category }}` у циклі) |
| `unique=True` у `name` | два товари з однаковою назвою не можна |
| `DecimalField(decimal_places=2, max_digits=10)` | гроші — тільки `Decimal`, не `float`; до 99 999 999.99 |

**`PROTECT` проти `CASCADE` — перевірено** (`shell -c`, транзакція з
відкатом): категорія «Phones» + товар «iPhone», `c.delete()` →

```
ProtectedError | Cannot delete some instances of model 'Category' because
they are referenced through protected foreign keys: 'Product.category'.
```

| `on_delete` | Видалили категорію з товарами |
|---|---|
| `CASCADE` | **мовчки** видаляються всі її товари |
| `PROTECT` | `ProtectedError`, нічого не видалено — спершу перенесіть або видаліть товари |
| `RESTRICT` | як `PROTECT`, але дозволяє, якщо товари видаляються тим самим каскадом з іншого боку |
| `SET_NULL` | `category = NULL` (потрібно `null=True`) — товар «без категорії» |
| `SET_DEFAULT` | категорія за замовчуванням (потрібно `default=`) |

Для довідника, на який посилаються документи, — `PROTECT`: одна
помилкова кнопка «Видалити» в адмінці не має стерти сотні товарів. У 1С
так само: елемент довідника, на який є посилання, не видаляється, а
лише позначається на видалення (контроль посилальної цілісності).

`sqlmigrate store 0001` (Product):

```sql
CREATE TABLE "store_product" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
  "name" varchar(100) NOT NULL UNIQUE, "slug" varchar(120) NOT NULL UNIQUE,
  "description" text NOT NULL, "price" decimal NOT NULL,
  "category_id" bigint NOT NULL REFERENCES "store_category" ("id") DEFERRABLE INITIALLY DEFERRED);
CREATE INDEX "store_product_category_id_574bae65" ON "store_product" ("category_id");
```

- `PROTECT` у SQL **не видно**: `REFERENCES` без `ON DELETE`. Перевіряє
  **Django** перед видаленням, а не база. Видалити категорію сирим SQL
  повз ORM — захисту `PROTECT` не буде;
- на FK Django **сам** створює індекс `category_id`;
- `unique=True` теж дає індекс — окремого `CREATE INDEX` для `name` і
  `slug` немає;
- `description` — `NOT NULL`: порожнє зберігається як `''`.

### 3.3. `Product` повністю — `stock`, `is_active`, `created_at`, `Meta.indexes`

Викладач дописав:

```python
    stock = models.PositiveIntegerField(default=0, verbose_name='Product Stock')
    is_active = models.BooleanField(default=True, verbose_name='Product Active')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Product Created')

    class Meta:
        ordering = ['name']
        verbose_name = 'Товар'
        verbose_name_plural = 'Товари'
        indexes = [
            models.Index(
                fields=['is_active', 'name'],
                name='product_active_name_idx',
            ),
        ]

    def __str__(self):
        return self.name
```

- `PositiveIntegerField` → у базі `CHECK ("stock" >= 0)`;
- `is_active` — «знято з продажу», а не видалено (як позначка на
  видалення в 1С): зв'язки із замовленнями цілі;
- `auto_now_add=True` — дата ставиться раз при створенні, у формі її не
  змінити;
- у `Category` підписи англійською, у `Product` — українською: в адмінці
  буде «Categories» поруч із «Товари».

Міграцію знову перестворено (`migrate store zero` → видалити
`0001_initial.py` → `makemigrations` → `migrate`). `sqlmigrate`:

```sql
CREATE INDEX "store_product_category_id_574bae65" ON "store_product" ("category_id");
CREATE INDEX "product_active_name_idx" ON "store_product" ("is_active", "name");
```

#### Складений індекс `(is_active, name)` — навіщо і чи працює

Індекс — як **алфавітний покажчик** у книзі: щоб знайти слово, не
гортаєш усі сторінки. Складений індекс — покажчик, відсортований спершу
за `is_active`, а **всередині** — за `name`. Саме під запит «каталог»:

```python
Product.objects.filter(is_active=True)   # + Meta.ordering = ['name']
# SELECT ... WHERE is_active = 1 ORDER BY name
```

**Перевірено `EXPLAIN QUERY PLAN`** (SQLite, `ministore`):

| QuerySet | План SQLite |
|---|---|
| `filter(is_active=True)` (+ ordering `name`) | `SEARCH … USING INDEX product_active_name_idx (is_active=?)` — **і пошук, і сортування** з індексу, без `TEMP B-TREE FOR ORDER BY` |
| `all()` (+ ordering `name`) | `SCAN … USING INDEX sqlite_autoindex_store_product_1` — індекс від `unique=True` на `name` |
| `filter(name='x')` | `SEARCH … USING INDEX sqlite_autoindex_store_product_1 (name=?)` |
| `filter(category_id=1)` | `SEARCH … USING INDEX store_product_category_id_… (category_id=?)` — індекс FK, створений Django сам |
| `filter(is_active=True, category_id=1)` | `SEARCH … USING INDEX product_active_name_idx (is_active=?)` — обрав складений, а не індекс FK |

**Важливо:**

- **порядок полів у складеному індексі має значення.** `(is_active,
  name)` допомагає `WHERE is_active=…` і `WHERE is_active=… ORDER BY
  name`, але **не** `WHERE name=…` сам по собі (як телефонна книга за
  «прізвище, ім'я» не допоможе знайти всіх «Іванів»). Для `name` тут
  працює окремий індекс від `unique=True`;
- **`unique=True` уже дає індекс** — `models.Index(fields=['name'])`
  поверх нього був би зайвим;
- таблиця **порожня** — план тут «здогадка» SQLite без статистики. На
  живих даних (і після `ANALYZE`) вибір між `product_active_name_idx` і
  індексом FK для останнього запиту може бути інший;
- індекс — **не безкоштовно**: кожен `INSERT`/`UPDATE` оновлює всі
  індекси таблиці, і вони займають місце. Індексують поля, за якими
  **часто** фільтрують і сортують, а не все підряд;
- `name=` в `models.Index` можна не писати — Django згенерує сам
  (обов'язковий лише для індексів з виразами). Явне ім'я зручніше: його
  видно в `EXPLAIN` і в міграціях. Обмеження — до 30 символів
  (`models.E034`).

У 1С: **індексування реквізиту** («Индексировать» / «Индексировать с
доп. упорядочиванием») — те саме; «з доп. упорядочуванням» — це якраз
складений індекс «поле + код/найменування».

### 3.4. Модель `Review` — відгук

```python
class Review(models.Model):
    """Review model"""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name='Product', related_name='reviews')
    author = models.CharField(max_length=100, verbose_name='Author')
    rating = models.PositiveSmallIntegerField(choices=[
        (1, "1 - Дуже погано"),
        (2, "2 - Погано"),
        (3, "3 - Задовільно"),
        (4, "4 - Добре"),
        (5, "5 - Відмінно"),
    ],
    verbose_name='Review')
    text = models.TextField(blank=True, verbose_name='Review')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Review Created')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Відгук'
        verbose_name_plural = 'Відгуки'

    def __str__(self):
        return f'{self.author}: {self.text}'
```

`__str__` на скріні ще набирався (`(self.text'` без дужки) — дописано за
змістом. Рядок `created_at` спершу був **сірою підказкою AI-автодоповнення
PyCharm** («Tab to complete») — це ще не код, поки не натиснули Tab.

Міграцію перестворено: одна `0001_initial` (Category, Product, Review,
індекс `product_active_name_idx`).

**`CASCADE` тут, `PROTECT` там** — правило з 3.2:

| Зв'язок | `on_delete` | Чому |
|---|---|---|
| `Product` → `Category` | `PROTECT` | категорія — довідник; видалення не має стерти товари |
| `Review` → `Product` | `CASCADE` | відгук — **частина** товару; без товару не потрібен |

У 1С так само: рядки табличної частини видаляються з документом, а
елемент довідника з посиланнями — ні.

**Перевірено** (`ministore`, транзакція з відкатом):

| Дія | Результат |
|---|---|
| `Review.objects.create(rating=9)` | **збережено** `9`; `get_rating_display()` → `9` (підпису немає) |
| `r.full_clean()` | `{'rating': ['Value 9 is not a valid choice.']}` |
| `rating=4` | `get_rating_display()` → `4 - Добре`; `str()` → `Olha: good` |
| `category.delete()` (є товар) | `ProtectedError` |
| `product.delete()` | відгуки видалено каскадом — `Review.objects.count()` → 0 |

**Важливо:**

- **`choices` перевіряються лише у формах і адмінці** (`full_clean()`).
  `create()`/`save()` і база пропускають будь-яке число. Жорсткий захист —
  `CheckConstraint` у `Meta`:
  `models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name='review_rating_1_5')`;
- `get_rating_display()` — метод, який Django створює сам для кожного
  поля з `choices` (`get_<поле>_display`); у шаблоні —
  `{{ review.get_rating_display }}`;
- `verbose_name='Review'` у `rating` і в `text` — схоже на копіювання:
  в адмінці обидві колонки підписані «Review»;
- `author` — рядок, не FK на користувача: залишити відгук може будь-хто,
  але «Іван» і «Іван» — не відрізнити;
- сучасний стиль для варіантів — `models.IntegerChoices` (як
  `TextChoices` `Level` в уроці 12); список кортежів — теж правильно;
- `related_name='reviews'` → `product.reviews.all()`. Список товарів з
  кількістю відгуків — друга класична N+1 (обернений зв'язок); ліки —
  `prefetch_related('reviews')` або `annotate(Count('reviews'))`.

### 3.5. Міграції, адмінка, суперкористувач

Викладач: `makemigrations` → `migrate` (`Applying store.0001_initial... OK`)
→ `check` (0) → `createsuperuser`.

```python
# store/admin.py
from django.contrib import admin
from .models import Category, Product, Review


admin.site.register(Category)
admin.site.register(Product)
admin.site.register(Review)
```

У нас: `admin.py` — так само; суперкористувач `admin` / `admin`
(`createsuperuser --noinput` + `DJANGO_SUPERUSER_PASSWORD`). У
`.vscode/launch.json` додано конфігурацію **«Django: ministore (урок 17,
:8017)»** — F5 запускає сервер під налагоджувачем.

`register` без класу `ModelAdmin` — найпростіша адмінка: список показує
лише `__str__`, без колонок, фільтрів і пошуку (усе це — урок 12).

### 3.6. Своя команда `manage.py` — заповнити базу

Викладач створює пакет **`store/managment/`** → `commands`. **Опечатка:**
правильно `management`. Перевірено (тестова команда `hello`):

| Папка | `python manage.py hello` |
|---|---|
| `store/managment/commands/` | `Unknown command: 'hello'. Did you mean shell?` |
| `store/management/commands/` | `hello` ✅ |

Django шукає команди **лише** в `<app>/management/commands/` і про
папку з іншою назвою мовчить — команда просто «не існує». Добрий приклад
для дебагінгу: код правильний, а причина — у назві папки (урок 12:
шлях обов'язковий, обидва `__init__.py`, клас — `Command`).

У нас — `store/management/commands/seed_data.py` (код викладача ще не
видно; наш колишній `seed.py` перенесено в команду, `seed.py` видалено):

```python
class Command(BaseCommand):
    """Заповнення бази."""

    help = "Заповнює магазин категоріями, товарами та відгуками"

    def add_arguments(self, parser) -> None:
        """Аргументи команди."""
        parser.add_argument("--reviews", type=int, default=4,
                            help="Максимум відгуків на товар")

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        """Запуск команди."""
        random.seed(17)
        ...  # видалити все → 3 категорії → 20 товарів → випадкові відгуки
```

```
> python manage.py seed_data
Категорій: 3, товарів: 20, відгуків: 41
> python manage.py seed_data --reviews 10
Категорій: 3, товарів: 20, відгуків: 103
> python manage.py help seed_data       # help і --reviews з add_arguments
```

- `random.seed(17)` — щоразу **ті самі** «випадкові» дані: зручно
  порівнювати кількість запитів до й після оптимізації;
- `@transaction.atomic` — впало посередині → база не лишиться
  наполовину заповненою;
- спершу `Review`, потім `Product`, потім `Category`: через `PROTECT`
  категорію з товарами не видалити;
- 17 з 20 товарів активні — для фільтра `is_active` та індексу
  `(is_active, name)`.

### 3.7. Django Debug Toolbar — панель налагоджувача

`pip install django-debug-toolbar` → **8.0.0** (встановлено в `.venv`
**і** в `.venv-1`: термінал VS Code користувача працює на `.venv-1`,
без пакета там сервер впаде з `No module named 'debug_toolbar'`).

Підключення — 4 кроки:

```python
# settings.py
INTERNAL_IPS = ['127.0.0.1']          # панель бачать лише з цих адрес

INSTALLED_APPS = [
    ...
    'store',
    'debug_toolbar',
]

MIDDLEWARE = [
    'debug_toolbar.middleware.DebugToolbarMiddleware',   # якомога вище
    'django.middleware.security.SecurityMiddleware',
    ...
]
```

```python
# urls.py
from debug_toolbar.toolbar import debug_toolbar_urls

urlpatterns = [
    path('admin/', admin.site.urls),
] + debug_toolbar_urls()
```

`debug_toolbar_urls()` — новий спосіб (з версії 4.4); у старих
підручниках — `path('__debug__/', include('debug_toolbar.urls'))`.

**Перевірено:** `check` — 0; живий сервер `:8017` — на
`/admin/login/` у HTML є `id="djDebug"`. Що панель показує в адмінці
(залогінений `admin`, 20 товарів, 41 відгук):

| Сторінка | SQL | Час | Шаблон |
|---|---|---|---|
| `/admin/` | 3 queries in 0.44ms | 259.55ms (перший запит — прогрів) | `admin/index.html` |
| `/admin/store/product/` | 5 queries in 0.53ms | 67.85ms | `admin/change_list.html` |
| `/admin/store/review/` | 5 queries in 0.58ms | 31.42ms | `admin/change_list.html` |

N+1 в адмінці поки немає: `list_display` порожній, у списку лише
`__str__` (назва товару / `автор: текст`) — FK не чіпаються. N+1
з'явиться у view зі `{{ product.category }}` і кількістю відгуків.

**Панелі:** History, Versions, **Time** (Python проти БД), Settings,
Headers, Request (GET/POST/сесія/user), **SQL** (кожен запит, час,
**дублікати** «N similar / duplicated queries», кнопки EXPLAIN і
Select), Static files, **Templates** (шаблони + контекст), Alerts, Cache,
Signals, Community, Redirects, Profiling (вимкнена за замовчуванням).

**Чому панель може не з'явитися:**

| Причина | Що робити |
|---|---|
| `DEBUG = False` | панель працює лише при `True` |
| IP не в `INTERNAL_IPS` (Docker, `localhost` як `::1`) | заходити на `http://127.0.0.1:…`, додати свій IP |
| у відповіді немає `</body>` (JSON, `HttpResponse("ok")`) | панель вставляється перед `</body>`; для API — вкладка History |
| middleware нижче `GZipMiddleware` | ставити якомога вище |

Це **middleware** (розділ 2.1): на проході вгору дописує свій HTML перед
`</body>`. **Тільки для розробки** — на проді показала б усім SQL і
налаштування.

### 3.8. Команда викладача `seed_store` і три помилки по дорозі

Викладач виправив `managment` → `management` і написав
`store/management/commands/seed_store.py`. Видно рядки 46–76
(`handle`); рядки 1–45 (`categories`, `brands`, `product_types`) на
скрінах не видно — у нас **вгадано** (4 категорії, 6 брендів, типи
товарів на кожну категорію).

```python
@transaction.atomic
def handle(self, *args, **options):
    rng = random.Random(42)

    category_objects = {}

    for name, slug, description in self.categories:
        category, _ = Category.objects.get_or_create(slug=slug, defaults={
            "name": name,
            "description": description,
        })
        category_objects[slug] = category
    self.stdout.write(self.style.SUCCESS(f'Категорій доступно: {len(category_objects)}'))

    created_products = 0

    for category_slug, category in category_objects.items():
        product_type_options = self.product_types[category_slug]

        for number in range(1, 26):
            brand = self.brands[(number - 1) % len(self.brands)]
            product_type = product_type_options[(number - 1) % len(product_type_options)]

            name = f"{brand} {product_type} {number:03d}"
            slug = f"{category_slug}-product-{number:03d}"
            price = rng.randint(20, 2000) + rng.choice([0, 49, 99])
            stock = rng.randint(0, 150)

            product, was_created = Product.objects.get_or_create(
                slug=slug,
                defaults={...},          # далі на скріні не видно
            )
```

**Помилки викладача по черзі — усі відтворено:**

| # | Що написано | Помилка | Виправлення |
|---|---|---|---|
| 1 | папка `managment` | `Unknown command` (мовчки не знаходить) | `management` |
| 2 | `get_or_create(slug=slug, default={...})` | `FieldError: Cannot resolve keyword 'default' into field. Choices are: description, id, name, products, slug` | **`defaults`** — з «s» |
| 3 | `self.product_types[category_slug]` | `KeyError: 'accessories'` (рядок 63) | у `product_types` немає ключа, який є серед slug у `categories` — ключі мають збігатися буква в букву |

Чому `default=` дає `FieldError`: у `get_or_create` спецслово лише
**`defaults`** («заповнити, якщо створюємо»); **усе інше** — умови
пошуку, як у `filter()`. `default` Django шукає як **поле** моделі.

**Четверта пастка — `IntegrityError` при наявних даних (перевірено).**
У нашій базі лежали дані від `seed_data`: «Смартфони» зі slug `phones`.
`seed_store` шукає `slug='smartphones'` → не знаходить → створює →
`name='Смартфони'` уже є, а `name` — `unique=True`:

```
django.db.utils.IntegrityError: UNIQUE constraint failed: store_category.name
```

`get_or_create` шукає **лише** за аргументами поза `defaults`. Якщо
інше унікальне поле (`name`) збігається з чужим записом — створення
падає. Ліки: однакові `slug` для однакових `name`, або очистити дані
(відгуки → товари → категорії, через `PROTECT`), або шукати за тим
полем, яке збігається.

Інший варіант тієї ж «двійки з одним ключем» —
`MultipleObjectsReturned: get() returned more than one Review -- it
returned 6!`: `get_or_create(author='Іван', …)` — пошук за
**неунікальним** полем, а всередині `get()`, який вимагає рівно один
запис.

**Після очищення (перевірено):**

```
> python manage.py seed_store          # 1-й запуск
Категорій доступно: 4
Створено товарів: 100
> python manage.py seed_store          # 2-й запуск
Категорій доступно: 4
Створено товарів: 0                    ← get_or_create знайшов усе, дублів немає
```

`Apple Case 001` / `accessories-product-001` / `1529.00`…

**`seed_data` (наш) проти `seed_store` (викладача):**

| | `seed_data` | `seed_store` |
|---|---|---|
| повторний запуск | **видаляє все** і створює заново | `get_or_create` — знаходить наявне, **дописує** відсутнє |
| ручні правки в адмінці | губляться | лишаються |
| випадковість | `random.seed(17)` — глобальний `random` | `random.Random(42)` — **свій** генератор, глобальний не чіпає |
| обсяг | 3 × ~7 товарів + 41 відгук | 4 × 25 = **100** товарів, відгуків немає (у видимій частині) |

Обидві ідемпотентні, але різними способами. **Не змішувати:** після
`seed_data` запуск `seed_store` падає з `IntegrityError` (різні slug при
однакових назвах категорій).

`price = rng.randint(20, 2000) + rng.choice([0, 49, 99])` дає ціле
(`1529`, `1494`), тож копійок у цінах немає — `DecimalField` зберігає
`1529.00`.

### 3.9. View викладача — `product_list` і `product_detail`

```python
def product_list(request):
    products = Product.objects.filter(is_active=True).select_related("category")
    category_slug = request.GET.get('category')
    if category_slug:
        products = products.filter(category__slug=category_slug)
    search_query = request.GET.get('q', "").strip()
    if search_query:
        products = products.filter(name__icontains=search_query)

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "store/product_list.html", {
        "page_obj": page_obj,
        "category_slug": category_slug or "",
        "search_query": search_query,
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category"),
        slug=slug,
        is_active=True,          # рядок 32 на скріні закритий підказкою — вгадано
    )
    return render(request, "store/product_detail.html", {   # ще набирав — вгадано
        "product": product,
    })
```

`store/urls.py`, `include` у проєктному `urls.py` і шаблони
`templates/store/product_list.html` / `product_detail.html` — **наші**
(у викладача ще не показані): список з пошуком, назвою категорії й
пагінацією; деталі з відгуками.

- Ланцюжок QuerySet **лінивий** (урок 11): `filter` → `filter` →
  `filter` — один SQL, виконується лише в шаблоні/пагінаторі;
- `request.GET.get('q', "").strip()` — без `q` не впаде, пробіли
  обрізано;
- `get_page()` прощає помилки: `?page=999` → остання сторінка,
  `?page=abc` → перша (урок 13; `page()` кинув би `EmptyPage`);
- `get_object_or_404(QuerySet, …)` — першим аргументом можна дати не
  модель, а **QuerySet** із `select_related`;
- `is_active=True` у деталях — неактивний товар за прямою адресою → 404.

**Перевірено** (`seed_store`: 4 категорії × 25 = 100 активних товарів;
анонім, `CaptureQueriesContext`):

| Запит | Код | SQL | Результат |
|---|---|---|---|
| `/` | 200 | **2** | сторінка 1 з 9 (100 / 12) |
| `/?category=laptops` | 200 | 2 | 1 з 3 (25 / 12) |
| `/?q=apple` і `/?q=APPLE` | 200 | 2 | 1 з 2 — регістр не важить (латиниця) |
| `/?page=999` | 200 | 2 | **9 з 9** — `get_page` |
| `/?page=abc` | 200 | 2 | 1 з 9 |
| `/product/laptops-product-001/` | 200 | 2 | товар + відгуки |
| `/product/nope/` | 404 | 1 | `get_object_or_404` |
| `/` **без** `select_related` | 200 | **14** | 2 + **12** запитів до `store_category` — N+1 на кожен товар сторінки |

Два запити на списку — це `COUNT(*)` пагінатора + `SELECT … JOIN
store_category … LIMIT 12`. Без `select_related` N+1 обмежений
**розміром сторінки** (12), а не всіма 100 товарами — пагінація теж
оптимізація.

**Пастка пошуку:** `icontains` у SQLite не працює з кирилицею (урок 11:
`LOWER` лише для ASCII). Назви товарів у `seed_store` латиницею — тому
працює; «смарт» з малої шукав би «Смарт…» марно.

### 3.10. Шаблони через `base.html`

Викладач створив `store/urls.py` і `templates/store/`: `base.html`
(поки порожній каркас `lang="uk"`), `product_list.html`,
`product_detail.html` — отже, наслідування `{% extends %}` (урок 15).

У нас `base.html` — каркас з `{% block title %}`, шапкою-посиланням на
список і `{% block content %}`; обидва шаблони переведено на
`{% extends 'store/base.html' %}`. Перевірено на живому сервері: `/`,
`/?category=laptops`, `/product/laptops-product-001/` — 200, `<title>`
з дочірнього блоку («Товари», «Apple Book 001»), шапка з `base.html`,
панель налагоджувача на місці.

**Важливо для Debug Toolbar:** панель вставляється перед `</body>`. Він
тепер лише в `base.html` — якщо дочірній шаблон забуде `extends`,
`</body>` не буде, і панель на цій сторінці зникне.

### 3.11. `base.html` викладача — стилі й namespace `store:`

```django
<title>{% block title %}MiniStore{% endblock %}</title>
<style>
    body {
        font-family: Arial, sans-serif;
        max-width: 11000px;
        margin: 30px auto;
        padding: 0 16px;
        background: #f5f7fa;
        color: #202733;
    }
</style>
...
<header>
    <h1><a href="{% url 'store:product_list' %}">MitiStore</a></h1>
</header>
```

**`{% url 'store:product_list' %}` — простір імен (namespace).** Перевірено:
без `app_name` у `store/urls.py` **усі** сторінки — 500:

```
NoReverseMatch: 'store' is not a registered namespace
```

Ліки — один рядок у `store/urls.py`:

```python
app_name = 'store'
```

Після цього **всі** `{% url %}` і `reverse()` для цього застосунку —
лише з префіксом: `'store:product_list'`, `'store:product_detail'`
(старе `'product_list'` без префікса вже не знайдеться). Навіщо: у
двох застосунків можуть бути маршрути з однаковим `name='list'` —
`store:list` і `blog:list` не сплутаються.

Помилка в `base.html` ламає **кожну** сторінку, яка від нього
наслідується, — не одну.

Ще на скріні:

- `max-width: 11000px` — схоже на зайвий нуль (мабуть, `1100px`): з 11000
  обмеження ширини фактично немає;
- `MitiStore` замість `MiniStore` — опечатка в тексті (у `<title>`
  правильно);
- `{% block content %}` у викладача ще немає — без нього вміст дочірніх
  шаблонів **мовчки зникає** (урок 15: текст поза блоками
  відкидається). У нас додано `<main>{% block content %}{% endblock %}</main>`.

Перевірено після виправлення: `/` і `/product/laptops-product-001/` —
200, 12 посилань на товари, шапка «MitiStore», панель налагоджувача є.

### 3.12. `product_list.html` викладача

Середину шаблону на скріні закрило вікно автодоповнення — рядки 12,
14–23 відновлено за видимими шматками:

```django
{% extends "store/base.html" %}
{% block title %}
    Каталог MiniStore
{% endblock %}
{% block content %}
    Каталог товарів

    <form method="get">
        <input type="text" name="q" placeholder="Пошук товару..." value="{{ search_query }}">
        <button type="submit">Знайти</button>
    </form>
    <p>Знайдено товарів: {{ page_obj.paginator.count }}</p>

    <div class="products">
        {% for product in page_obj %}
            <article class="product-card">
                <h3>
                    <a href="{% url 'store:product_detail' product.slug %}">{{ product.name }}</a>
                </h3>
                <p>{{ product.category.name }} — {{ product.price }} грн</p>
            </article>
        {% empty %}
            <p>Товарів не знайдено</p>
        {% endfor %}
    </div>
    <nav class="pagination">
        {% if page_obj.has_previous %} … {% endif %}
        Сторінка {{ page_obj.number }} з {{ page_obj.paginator.num_pages }}
        {% if page_obj.has_next %} … {% endif %}
    </nav>
{% endblock %}
```

- **Автодоповнення PyCharm Professional** після `page_obj.` пропонує
  `has_next`, `has_previous`, `number`, `paginator`, `object_list`… з
  типом `Page`: IDE знає, що view передала в контекст об'єкт `Page`.
  Повний список того, що є в `page_obj`;
- у викладача між `</h3>` і `{% empty %}` **немає `</article>`** — схоже,
  одна з двох червоних помилок (`❗2`) у правому куті редактора. Тег
  треба закрити **до** `{% empty %}`: `empty` — гілка «товарів немає»,
  `<article>` у ній не відкривався;
- «Каталог товарів» — голий текст без `<h1>` (поки так на скріні).

**Перевірено** (живий сервер `:8017`):

| Запит | «Знайдено» | Карток | Сторінка |
|---|---|---|---|
| `/` | 100 | 12 | 1 з 9 |
| `/?q=apple` | 20 | 12 | 1 з 2 |
| `/?q=zzz` | 0 | 0, «Товарів не знайдено» | 1 з 1 |
| `/?category=laptops&page=3` | 25 | 1 | 3 з 3 |

SQL на `/` — досі **2**: `{{ page_obj.paginator.count }}` не додає запит,
бо `COUNT(*)` пагінатор уже виконав і **закешував** (`count` —
`cached_property`).

### 3.13. `product_list.html` — остаточна версія і баг пагінації

Скрін цілком: картка `<article class="card">` лише з назвою-посиланням
(без категорії й ціни), посилання «Попередня сторінка» / «Наступна
сторінка» (друге ще набирав — вгадано за першим):

```django
<nav class="pagination">
    {% if page_obj.has_previous %}
        <a href="?page={{ page_obj.previous_page_number }}&q={{ search_query }}">Попередня сторінка</a>
    {% endif %}
    Сторінка {{ page_obj.number }} з {{ page_obj.paginator.num_pages }}
    {% if page_obj.has_next %}
        <a href="?page={{ page_obj.next_page_number }}&q={{ search_query }}">Наступна сторінка</a>
    {% endif %}
</nav>
```

`</article>` у викладача досі немає (лишилась одна червона помилка
`❗1`) — у нас закрито перед `{% empty %}`.

**Баг — фільтр категорії губиться при гортанні (перевірено):**

| Крок | Результат |
|---|---|
| `/?category=laptops` | «Знайдено товарів: **25**», посилання «Наступна» → `?page=2&q=` |
| перехід за посиланням | «Знайдено товарів: **100**», «Сторінка 2 з 9», перший товар `Apple Case 025` — **аксесуар**, не ноутбук |

У посиланні є `q`, але немає `category` — view на другій сторінці не
знає про фільтр. Пошук `q` переживає гортання, категорія — ні. Ліки:

```django
?page={{ page_obj.next_page_number }}&q={{ search_query }}&category={{ category_slug }}
```

(`category_slug` view вже кладе в контекст як `""`, якщо фільтра немає —
порожній `category=` view ігнорує, бо `if category_slug:`).

Класична помилка пагінації з фільтрами: **кожен** параметр фільтра треба
передавати в посилання сторінок. Надійніше — тег, який копіює весь
`request.GET` і міняє лише `page` (у Django 5.1+ є вбудований
`{% querystring page=page_obj.next_page_number %}`).

**Виправлено у нас** — тег `{% querystring %}` (Django 5.1+, тож і в
5.2 викладача):

```django
<a href="{% querystring page=page_obj.previous_page_number %}">Попередня сторінка</a>
<a href="{% querystring page=page_obj.next_page_number %}">Наступна сторінка</a>
```

Перевірено:

| Сторінка | Знайдено | Посилання |
|---|---|---|
| `?category=laptops` | 25, 1 з 3 | `?category=laptops&page=2` |
| `?category=laptops&page=2` | 25, 2 з 3 | `…&page=1`, `…&page=3` — категорія **збереглась** |
| `?q=apple&category=smartphones` | 5, 1 з 1 | посилань немає — одна сторінка |
| `?page=2` | 100, 2 з 9 | `?page=1`, `?page=3` — без «сміття» `q=&category=` |
| `?q=book&page=2` | 25, 2 з 3 | `?q=book&page=1`, `?q=book&page=3` |

`querystring` бере **поточний** `request.GET`, замінює лише `page` і
нічого не додає зайвого: немає фільтра — немає й порожніх `&q=`. Новий
фільтр у view (наприклад, `sort`) підхопиться сам, шаблон міняти не
треба.

### 3.14. `product_detail.html` викладача

```django
{% extends "store/base.html" %}
{% block title %}
    {{ product.name }} - Mini Store
{% endblock %}
{% block content %}
    <a href="{% url 'store:product_list' %}">До каталогу</a>

    <article class="card">
        <h2>{{ product.name }}</h2>
    <p>Категорія: {{ product.category.name }}</p>
    </article>

{% endblock %}
```

Рядок 10 на скріні ще набирався (`{{ | }}`) — `product.category.name`
вгадано. Наші відгуки й ціну з шаблону прибрано — як у викладача.

- Порожні `{{ }}` — **не** «мовчки порожньо», а падіння: перевірено
  `TemplateSyntaxError: Empty variable tag on line 1`. Відсутня
  **змінна** (`{{ usre }}`) дає `""`, а порожній **тег** — помилку
  розбору шаблону (як `{% fro %}`, урок 16, розділ 0.7b). Імовірно, це
  і є червона `❗1` у редакторі;
- `/product/laptops-product-001/` — 200, `<title>` «Apple Book 001 - Mini
  Store», «Категорія: Ноутбуки», **SQL: 1**. `select_related("category")`
  у view → товар і категорія одним `JOIN`; без нього
  `{{ product.category.name }}` дав би другий запит. (Із відгуками в
  шаблоні було 2: `product.reviews.all` — окремий запит.)

У викладача рядок 10 — справді `{{ product.category.name }}`, `<p>`
з відступом усередині `<article>`; червона помилка зникла,
`runserver` на `:8000` — без помилок. У нас — те саме, `:8017` з Debug
Toolbar.

### 3.15. `select_related` — лише там, де шаблон чіпає зв'язок

У `product_list.html` викладача категорія **не виводиться** (лише
`product.name`), а у view стоїть `.select_related("category")`.
Перевірено (`CaptureQueriesContext`, `/`):

| `product_list` | SQL | `JOIN store_category` |
|---|---|---|
| з `select_related("category")` | 2 | **є** — зайвий |
| без нього | 2 | немає |

N+1 немає в обох випадках: його спричиняє не модель, а **звернення до
зв'язку в шаблоні** (`{{ product.category.name }}` у циклі). Немає
звернення — немає додаткових запитів, а `select_related` лише робить
JOIN і тягне колонки категорії даремно.

| Сторінка | Шаблон чіпає `category`? | `select_related("category")` |
|---|---|---|
| `product_list` | ні (лише назва) | **зайвий** |
| `product_detail` | так («Категорія: …») | **потрібен**: 1 запит замість 2 |

**Правило:** оптимізацію підбирають під те, що **реально виводить
шаблон**. Додали `{{ product.category }}` у список — додайте
`select_related`; прибрали — приберіть. Перевіряти не «на око», а
лічильником: Debug Toolbar → SQL, або `assertNumQueries` у тестах.
