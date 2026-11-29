# Урок 31 — Веб-роутинг, NGINX та моніторинг

Конспект розібраного. Поповнюється по ходу заняття.

---

## 0. Повторення уроку 30 — Celery: асинхронні задачі та черги

### 0.1. Що було

```
синхронний ланцюжок  запит чекає лист + PDF + API → браузер крутить коло, воркер зайнятий
таймаут              довгий запит рве хтось по дорозі: браузер, gunicorn, проксі
producer             хто кладе задачу в чергу: task.delay(...) / apply_async(...)
broker               де лежить черга: Redis (/0) або RabbitMQ
worker               окремий процес celery worker, бере задачі й виконує
result backend       де статус і результат: Redis (/2) або БД
app = Celery(...)    celery.py: broker=, backend=, conf.update(...), imports=(...)
@app.task            звичайна функція стає задачею
три виклики          f() — тут і зараз; f.delay() — у чергу; f.apply_async(countdown=, queue=)
AsyncResult(id)      .state (PENDING/STARTED/SUCCESS/FAILURE), .result, .date_done
task_monitor.py      цикл опитування статусу задачі за id
--pool               solo — по одній; threads --concurrency=2 — паралельно
redis30              Redis у Docker на 127.0.0.1:6379 (у викладача Memurai)
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| Що в чергу | усе довге й необов'язкове для відповіді: листи, звіти, імпорт, чужі API |
| Аргументи задачі | прості й серіалізовані в JSON: `id`, рядки, числа — **не** об'єкти моделі |
| Код на рівні модуля | у файлі задач — лише визначення; виклик `send_email(...)` при імпорті = зайві листи (помилка викладача) |
| Воркер — окремий процес | сам із Django не стартує; у Docker Compose — окремий сервіс |
| `PENDING` | означає і «ще в черзі», і «такого id взагалі нема» — Celery їх не розрізняє |
| Результати | backend не вічний: `result_expires`, інакше Redis пухне |
| Ідемпотентність | задачу можуть виконати двічі (повтор, падіння воркера) — це не має ламати дані |

### 0.3. Питання для самоперевірки

1. Чим відрізняються `send_email(...)`, `send_email.delay(...)` і
   `send_email.apply_async(countdown=60)`?
2. Навіщо брокер, якщо є result backend? Чи можна обійтися одним Redis?
3. Задачу поставили в чергу, а воркер не запущено. Який статус
   покаже `AsyncResult(id).state`? А якщо id вигаданий?
4. Чому в задачу передають `order_id`, а не сам об'єкт `Order`?
5. Звіт поставили в чергу, клієнт отримав `task_id`. Як клієнт
   дізнається, що звіт готовий? (Два варіанти: опитувати
   `GET /tasks/<id>/` або воркер сам повідомить — лист, webhook.)
6. На сервері працюють Django (gunicorn), воркер Celery і Redis. Хто
   приймає запит із інтернету на порт 80/443 і роздає `/static/`?
   (Відповідь: **не** gunicorn — ось тема уроку.)

### 0.4. Місток до уроку 31 — «хто стоїть перед Django»

Досі ми відкривали сайт так: `python manage.py runserver` або
gunicorn на порту `8000`, і браузер ходив **прямо** туди. У
продакшні так не роблять: перед застосунком стоїть **веб-сервер /
зворотний проксі** (reverse proxy) — найчастіше **NGINX**.

```
без проксі:   браузер ──► gunicorn :8000 (Django)   — сам роздає статику, сам тримає HTTPS, сам усе

з NGINX:      браузер ──► NGINX :80/:443 ─┬─► /static/, /media/  → файли з диска (швидко, без Python)
                                          ├─► /api/, /admin/     → gunicorn :8000 (Django)
                                          └─► /flower/           → Flower :5555 (моніторинг Celery)
```

Що бере на себе NGINX:

| Задача | Чому не Django |
|---|---|
| **роутинг за адресою** (`location /api/`, `location /static/`) | один вхід 80/443 — багато застосунків за ним |
| **статика й медіа** | віддати файл з диска NGINX уміє в рази швидше за Python |
| **HTTPS** (сертифікат, `ssl_certificate`) | шифрування один раз на вході, далі — звичайний HTTP усередині |
| **повільні клієнти** | NGINX буферизує запит/відповідь, воркер gunicorn не чекає повільний мобільний інтернет |
| **таймаути й ліміти** (`proxy_read_timeout`, `client_max_body_size`) | той самий «хто рве довгий запит» з уроку 30 (розділ 1.1) |
| **балансування** (`upstream` з кількома серверами) | кілька копій Django за однією адресою |
| **заголовки** `X-Forwarded-For`, `X-Forwarded-Proto` | щоб Django знав справжній IP клієнта і що був HTTPS |

**Моніторинг** — друга половина теми: як дізнатися, що сервіс живий і
не тормозить, **раніше** за користувача. Що зазвичай дивляться:

```
логи           access.log / error.log NGINX, логи gunicorn і воркера Celery
health-check   GET /health/ → 200 OK (або 503, якщо БД/Redis недоступні)
метрики        кількість запитів, час відповіді, 4xx/5xx, черга Celery (Prometheus)
дашборди       графіки метрик (Grafana), Flower — для задач Celery
алерти         «5xx > 1 % за 5 хв» → повідомлення в Telegram/пошту
```

Зв'язок з уроком 30: NGINX — **перший**, хто бачить запит, тому і
таймаут на довгий звіт, і розкладка «синхронно чи в чергу» видна саме
в його логах (`504 Gateway Timeout` = gunicorn не встиг).

### 0.5. Як у 1С

| NGINX / моніторинг | 1С |
|---|---|
| NGINX перед gunicorn | **Apache / IIS перед сервером 1С** при веб-публікації бази (`default.vrd`, модуль `wsap24.dll`) |
| `location /api/ { proxy_pass ...; }` | публікація HTTP-сервісу: `http://сервер/база/hs/<корінь>/...` |
| кілька `location` — кілька застосунків | кілька публікацій в одному Apache: `/Miroshnichenko`, `/TestCF`, ... |
| `upstream` з кількома серверами | кластер 1С: кілька робочих серверів, менеджер кластера розподіляє сеанси |
| `access.log`, `error.log` | журнал Apache + **журнал реєстрації** 1С |
| метрики, дашборди | консоль кластера (сеанси, з'єднання, блокування), технологічний журнал (ТЖ), ЦУП |
| health-check `/health/` | HTTP-сервіс «пінг», який перевіряє, що база відповідає |
| алерти | регламентне завдання, що шле повідомлення при помилках |

Відмінність: у 1С веб-сервер лише **передає** запит модулю платформи
(сесії, ліцензії, авторизацію робить сама 1С). NGINX перед Django —
окрема програма зі своєю конфігурацією: він не знає нічого про Django,
лише «цей шлях — на цей порт, ці файли — з цієї папки».

Ще ближча аналогія — наш сервер ai: `https://ai.ibis-arm.com/web/`,
`/instructions/`, `/mobile-apps/stats/` — **одна адреса, різні
застосунки** за різними шляхами. Це і є веб-роутинг на проксі.

---

## 1. Застосунок на WSGI (викладач, 28.11)

### 1.1. Що таке WSGI

**WSGI** (Web Server Gateway Interface, PEP 3333) — домовленість, як
веб-сервер передає запит Python-застосунку і забирає відповідь.
Застосунок — це **будь-яка функція** (або об'єкт із `__call__`) такого
вигляду:

```python
def application(environ, start_response):
    status = '200 OK'
    headers = [('Content-Type', 'text/plain; charset=utf-8')]
    start_response(status, headers)
    return [b'Hello, WSGI!']
```

| Що | Навіщо |
|---|---|
| `environ` | словник із запитом: `REQUEST_METHOD`, `PATH_INFO`, `QUERY_STRING`, заголовки `HTTP_*` |
| `start_response(status, headers)` | сервер отримує статус і заголовки відповіді |
| `return [...]` | тіло відповіді — ітерабельне з **байтів** (`bytes`, не `str`) |

### 1.2. Хто з ким говорить

```
браузер ──HTTP──► NGINX :80 ──HTTP──► gunicorn :8000 ──WSGI-виклик──► application(environ, start_response)
                                       (WSGI-сервер)                   (Django / Flask / своя функція)
```

- **NGINX** WSGI не знає — він просто проксіює HTTP (`proxy_pass`).
- **WSGI-сервер** (gunicorn, uWSGI, waitress) перетворює HTTP-запит на
  `environ` і викликає функцію.
- **Django** вже містить таку функцію: `project/wsgi.py` →
  `application = get_wsgi_application()`. Тому
  `gunicorn project.wsgi:application`.
- **ASGI** (урок 23) — асинхронний «брат» WSGI: `async def app(scope,
  receive, send)`, сервери uvicorn / daphne; потрібен для WebSocket і
  `async`-в'юх.

### 1.3. Простий роутинг вручну

```python
def application(environ, start_response):
    path = environ.get('PATH_INFO', '/')
    if path == '/':
        body, status = 'Головна', '200 OK'
    elif path == '/health/':
        body, status = 'OK', '200 OK'
    else:
        body, status = 'Not found', '404 Not Found'
    start_response(status, [('Content-Type', 'text/plain; charset=utf-8')])
    return [body.encode('utf-8')]
```

Саме це за нас робить `urls.py` у Django: дивиться на `PATH_INFO` і
вибирає в'юху.

### 1.4. Запуск

```bash
# вбудований сервер Python (для навчання, будь-яка ОС)
python -c "from wsgiref.simple_server import make_server; import app; make_server('127.0.0.1', 8031, app.application).serve_forever()"

# Linux / Docker
gunicorn app:application --bind 0.0.0.0:8031 --workers 2

# Windows (gunicorn на Windows не працює — потрібен fork)
pip install waitress
waitress-serve --listen=127.0.0.1:8031 app:application
```

Пастка: `return 'текст'` замість `return [b'...']` — сервер ітерує
рядок посимвольно і падає на `str` замість `bytes`.

### 1.5. Як у 1С

| WSGI | 1С |
|---|---|
| `application(environ, start_response)` | модуль HTTP-сервісу: функція-обробник `ЗапросHTTP` → `ОтветHTTP` |
| `environ['PATH_INFO']`, `REQUEST_METHOD` | `Запрос.ОтносительныйURL`, `Запрос.HTTPМетод` |
| `start_response('200 OK', headers)` | `Новый HTTPСервисОтвет(200)`, `Ответ.Заголовки` |
| gunicorn / waitress | модуль `wsap24.dll` в Apache — міст між веб-сервером і платформою |

Відмінність: у 1С обробник отримує готовий об'єкт запиту, а WSGI дає
сирий словник `environ` — Django поверх нього будує `HttpRequest`.

### 1.6. Застосунок на ASGI і порівняння з WSGI

**ASGI** (Asynchronous Server Gateway Interface) — асинхронний
наступник WSGI. Застосунок — `async`-функція з трьома аргументами:

```python
async def application(scope, receive, send):
    if scope['type'] != 'http':
        return
    await send({
        'type': 'http.response.start',
        'status': 200,
        'headers': [(b'content-type', b'text/plain; charset=utf-8')],
    })
    await send({
        'type': 'http.response.body',
        'body': 'Hello, ASGI!'.encode('utf-8'),
    })
```

Запуск: `pip install uvicorn` → `uvicorn app:application --port 8031`
(працює і на Windows). Django: `project/asgi.py` →
`uvicorn project.asgi:application`.

| | WSGI | ASGI |
|---|---|---|
| Функція | `def app(environ, start_response)` | `async def app(scope, receive, send)` |
| Модель | синхронна: один запит — один потік/процес, поки не відповість | асинхронна: на `await` воркер бере інші запити |
| Запит | словник `environ` | `scope` (опис) + `receive()` (тіло частинами) |
| Відповідь | `start_response(...)` + `return [bytes]` | `await send({...})` події start / body |
| Протоколи | лише HTTP запит → відповідь | HTTP, **WebSocket**, lifespan (старт/стоп) |
| Сервери | gunicorn, uWSGI, waitress | uvicorn, daphne, hypercorn |
| Фреймворки | Django, Flask | Django (`asgi.py`), FastAPI, Starlette |
| Коли | звичайний сайт / API | багато очікування (чужі API, БД), чати, стрім, WebSocket |

Комбінація в продакшні: `gunicorn -k uvicorn.workers.UvicornWorker
project.asgi:application` — gunicorn керує процесами, uvicorn усередині
говорить ASGI. Перед ними, як і раніше, NGINX (для WebSocket у
`location` треба `proxy_set_header Upgrade $http_upgrade;` і
`Connection "upgrade"`).

1С: аналог ASGI нема — HTTP-сервіс 1С завжди синхронний (запит тримає
сеанс до відповіді), довге виносять у фонове завдання (урок 30).

### 1.7. Відмінність WSGI і ASGI — головне (питання на занятті)

**Одним реченням:** WSGI — воркер **стоїть і чекає**, поки запит
закінчиться; ASGI — на `await` воркер **відпускає** запит і бере
інший, а потім повертається.

Приклад: 3 запити, кожен 1 с чекає чужий API, один воркер.

```
WSGI:  запит1 ████████ │ запит2 ████████ │ запит3 ████████   → 3 с
ASGI:  запит1 ──await──────────►
       запит2 ──await──────────►                              → ~1 с
       запит3 ──await──────────►
```

| Питання | WSGI | ASGI |
|---|---|---|
| Як пишеться | `def` | `async def` + `await` |
| Під час очікування БД/API | воркер зайнятий | воркер обслуговує інші запити |
| WebSocket, довгі з'єднання | ні | так |
| Сервер | gunicorn, waitress | uvicorn, daphne |

Пастки:
- ASGI **не прискорює обчислення** (цикл, звіт, PDF) — лише очікування.
  Важке CPU — у Celery (урок 30).
- Синхронний код усередині `async def` (`requests.get`, ORM без
  `sync_to_async`) **блокує** весь цикл подій — виграш зникає (урок 23).
- Django підтримує обидва: `wsgi.py` і `asgi.py` лежать у кожному
  проєкті з коробки.

---

## 2. Схема продакшну: browser → nginx → gunicorn → Django → Sentry (схема викладача, 19:30)

![Схема викладача](img/scheme_nginx_sentry.png)

```
browser / client   :80
        │
        ▼
      nginx
     ┌──┴───────────────┐
     ▼                  ▼
  static          gunicorn :8000
                        │
                        ▼
                   django app
                        │
                        ▼
                     Sentry
```

| Блок | Що робить |
|---|---|
| **browser / client :80** | браузер або мобільний застосунок стукає на порт 80 (HTTP) / 443 (HTTPS) — порти за замовчуванням, тому в адресі їх не пишуть |
| **nginx** | єдиний вхід; дивиться на шлях і вирішує, куди віддати запит |
| **static** | `/static/`, `/media/` nginx віддає **сам** з диска — Python не працює взагалі |
| **gunicorn :8000** | WSGI-сервер (розділ 1): решту запитів nginx проксіює сюди (`proxy_pass http://127.0.0.1:8000;`) |
| **django app** | наш код: `urls.py` → в'юха → відповідь; викликається через `wsgi.py` |
| **Sentry** | сервіс **моніторингу помилок**: Django шле туди кожне необроблене виключення з трейсбеком, запитом, користувачем; Sentry групує однакові помилки і шле алерт |

### 2.1. Опис схеми — що намальовано

Викладач намалював п'ять прямокутників зверху вниз — це **шари**, через
які проходить запит у продакшні. Стрілки — напрямок запиту (відповідь
іде тим самим шляхом назад).

1. **`browser/client 80`** — верхній блок. Клієнт (браузер, мобільний
   застосунок, Postman) відкриває сайт. Число **80** — порт HTTP: саме
   на нього приходить запит ззовні. Клієнт не знає, що там далі, — для
   нього сайт це одна адреса.
2. **`nginx`** — одна стрілка входить, **дві виходять**. Це головна ідея
   схеми: nginx **розгалужує** запити.
3. **Ліва гілка → `static`** — CSS, JS, картинки, завантажені файли.
   nginx бере їх з папки на диску і одразу віддає клієнту. Далі стрілок
   нема: до Django такий запит не доходить.
4. **Права гілка → `gunicorn/8000`** — усе інше (сторінки, API, адмінка).
   gunicorn слухає порт **8000** лише всередині сервера, ззовні його не
   видно — туди ходить тільки nginx.
5. **`django app`** — gunicorn викликає наш застосунок
   (`wsgi.py → application`), Django формує відповідь.
6. **`Sentry`** — нижній блок, **без стрілки** від Django на схемі, але
   стоїть під ним: це не наступний крок запиту, а «спостерігач». Коли в
   Django виникає помилка, SDK Sentry відправляє звіт на сервер Sentry.
   Користувач отримує 500, а розробник — повідомлення з трейсбеком.

Три сценарії по схемі:

| Запит | Шлях | Хто відповідає |
|---|---|---|
| `GET /static/css/style.css` | client → nginx → static | nginx, з диска |
| `GET /api/books/` | client → nginx → gunicorn → django | Django, 200 + JSON |
| `GET /api/books/` з помилкою в коді | client → nginx → gunicorn → django ✗ → Sentry | клієнт бачить 500, звіт — у Sentry |

Чому порти різні: **80** — публічний, відкритий в інтернет; **8000** —
внутрішній, закритий фаєрволом. Якщо відкрити 8000 назовні, клієнти
підуть повз nginx: без статики, без HTTPS, без захисту від повільних
клієнтів.

### 2.2. Що таке Sentry (питання на занятті)

**Sentry** — сервіс, який **збирає помилки застосунку** і показує їх
розробнику. Замість «користувач подзвонив: у мене щось не працює» —
лист / повідомлення в Telegram зі стектрейсом за секунду після падіння.

Як працює:

```
django app ──виключення──► sentry_sdk (у нашому процесі) ──HTTPS──► сервер Sentry ──► веб-панель + алерт
```

1. У проєкт ставимо бібліотеку `sentry-sdk` і викликаємо
   `sentry_sdk.init(dsn=...)` у `settings.py`.
2. SDK «підписується» на необроблені виключення Django, Celery, логера
   (`logger.error(...)`).
3. Сталася помилка → SDK збирає **подію**: трейсбек із значеннями
   змінних, URL, метод, заголовки, користувач, версія коду, сервер.
4. Подія летить на сервер Sentry. Там однакові помилки **групуються в
   одну issue** («`KeyError: 'price'` у `views.py:42` — 340 разів, 57
   користувачів»), а не 340 окремих рядків.
5. Нова issue або сплеск → **алерт** (пошта, Slack, Telegram).

Що є в панелі:

| Що | Навіщо |
|---|---|
| **Issues** | список помилок, згрупованих; статус: нова / вирішена / ігнорується |
| **Stack trace + locals** | рядок коду, де впало, і значення змінних у той момент |
| **Breadcrumbs** | «хлібні крихти» — що відбувалося перед падінням: SQL-запити, HTTP-виклики, логи |
| **Releases** | у якій версії помилка з'явилась і в якій зникла |
| **Performance** | повільні запити і в'юхи (`traces_sample_rate`) |
| **Alerts** | правила: «нова помилка», «> 100 подій за годину» |

Де взяти: **sentry.io** (хмара, є безкоштовний план) або **self-hosted**
(Docker, код відкритий) — коли дані не можна віддавати назовні.

Перевірка, що працює:

```python
def trigger_error(request):
    return 1 / 0
```

`path('sentry-debug/', trigger_error)` → відкрити → у панелі Sentry
з'являється `ZeroDivisionError`.

Sentry і логи — не одне й те саме:

| Логи (`access.log`, `logging`) | Sentry |
|---|---|
| усе підряд, текстом у файлі | лише помилки (і повільні запити) |
| треба самому зайти на сервер і шукати | помилка сама приходить повідомленням |
| 1000 однакових рядків | одна issue з лічильником |
| без змінних | значення змінних у кожному кадрі стека |

Пастки:
- **Персональні дані**: у подію потрапляють заголовки, тіло запиту,
  змінні — паролі, токени, телефони. `data_collection={"user_info": False}`
  + `before_send` для чищення (у sentry-sdk 2.x це була опція
  `send_default_pii` — у 3.x її прибрали, розділ 6.4).
- **Ліміт подій**: цикл, що падає 10 000 разів за хвилину, з'їдає
  місячну квоту плану.
- Помилку, яку ми **самі** перехопили `try/except` і нікуди не
  записали, Sentry не побачить — треба `logger.exception(...)` або
  `sentry_sdk.capture_exception(e)`.

1С: найближче — **«Сервис регистрации ошибок»** (платформа 8.3.22+):
при помилці 1С формує звіт (стек, версія, користувач) і шле на
вказаний сервер; групування — на стороні сервісу. Журнал реєстрації —
це радше «логи»: усе підряд, шукати самому.

Мінімальний конфіг nginx під цю схему:

```nginx
server {
    listen 80;
    server_name example.com;

    location /static/ {
        alias /app/staticfiles/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Підключення Sentry до Django (`pip install sentry-sdk`):

```python
import sentry_sdk

sentry_sdk.init(
    dsn=os.getenv('SENTRY_DSN'),
    traces_sample_rate=0.1,
    data_collection={"user_info": False},
)
```

- `dsn` — адреса проєкту в Sentry; це секрет → у `.env`, не в git.
- `traces_sample_rate=0.1` — 10 % запитів шлють ще й час виконання
  (performance-моніторинг); 1.0 на проді — дорого.
- Інтеграція з Django і Celery вмикається сама, якщо пакети встановлені.

Пастки:
- `DEBUG = True` на проді — помилки видно користувачу, а не в Sentry.
  На проді `DEBUG = False`, трейсбеки — лише в Sentry.
- `collectstatic` забули — nginx шукає файли в `alias`, а їх там нема →
  сайт без CSS.
- Без `X-Forwarded-Proto` Django думає, що запит був по HTTP, —
  редиректи й `request.is_secure()` ламаються.

Як у 1С:

| Схема | 1С |
|---|---|
| nginx | Apache / IIS з веб-публікацією |
| gunicorn | `wsap24.dll` — міст до платформи |
| django app | сервер 1С з конфігурацією |
| Sentry | журнал реєстрації + технологічний журнал; у 1С є ще «Сервіс регистрации ошибок» (8.3.22+), який шле звіти про помилки на свій сервер — найближчий аналог |

---

## 3. Практика: проєкт `web_routing_monitoring` (викладач, 19:35)

![Екран викладача](img/web_routing_monitoring_settings.png)

У викладача: PyCharm, Python 3.11, свій `.venv` у папці проєкту.
Пакет налаштувань названо **`config`** (а не ім'ям проєкту) — так
зручніше: `config.settings`, `config.wsgi`, `config.asgi`.

```bash
django-admin startproject config .
python .\manage.py startapp products
```

У нас: `Урок 31/практика/web_routing_monitoring`; спершу venv уроку 26
(Django 5.2), з розділу 6.2 — свій `Урок 31/практика/.venv` за
`requirements.txt` викладача (Django 5.2.19 + sentry-sdk 3.0.1). У
загальному `.venv` — Django 6.1.

```
web_routing_monitoring/
├── config/
│   ├── __init__.py
│   ├── asgi.py       ← ASGI-вхід (розділ 1.6)
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py       ← WSGI-вхід для gunicorn (розділ 1)
├── products/
│   └── migrations/ ...
└── manage.py
```

### 3.1. `settings.py` — `INSTALLED_APPS` (викладач, 19:35)

```python
INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'products',
]
```

Зауваження:
- У списку **нема `'django.contrib.admin'`** (у шаблоні він перший).
  А в `config/urls.py` із шаблону лишився `path('admin/',
  admin.site.urls)` → `manage.py check` падає:
  `LookupError: No installed app with label 'admin'.` У викладача
  `check` проходить. Спершу ми вирішили, що проєкт створено в PyCharm
  без адмінки, і прибрали `admin` з `urls.py` (3.2). **Це виявилось
  неправильно**: на екрані 20:29 (розділ 3.17) у `config/urls.py`
  викладача `admin/` є і сервер працює — отже, `admin` у
  `INSTALLED_APPS` на місці (на першому скриншоті, мабуть, рядок був
  прокручений/ще не збережений). Повернули.
- `DEBUG = True`, `ALLOWED_HOSTS = []` — поки локально. За nginx на проді
  буде `DEBUG = False` і `ALLOWED_HOSTS = ['example.com']` (розділ 2).
- Лапки одинарні — шаблон PyCharm / Django 4. Django 5+ генерує подвійні.

### 3.2. `config/urls.py`, `check`, `migrate` (викладач, 19:36)

![check і migrate](img/check_migrate.png)

`urls.py` без адмінки:

```python
from django.urls import path

urlpatterns = [
]
```

```bash
python .\manage.py check     # System check identified no issues (0 silenced).
python .\manage.py migrate   # таблиці auth, contenttypes, sessions → db.sqlite3
```

`check` — перевірка проєкту без запуску сервера (налаштування, моделі,
URL). Корисно після правок `settings.py` — помилку видно одразу, а не
при першому запиті. У 1С аналог — «Проверка конфигурации».

### 3.3. `products/views.py` — перша в'юха (викладач, 19:39)

![views.py](img/products_views.png)

```python
from django.http import JsonResponse


def home(request):
    return JsonResponse({'message': 'W!'})
```

- `JsonResponse` — звичайна Django-відповідь, яка сама робить
  `json.dumps(...)` і ставить `Content-Type: application/json`. DRF для
  цього не потрібен.
- Перший аргумент — **словник**. Список (`JsonResponse([1, 2])`) без
  `safe=False` дасть `TypeError` — захист від старої JSON-уразливості.
- У дереві викладача ще `templates/` (PyCharm створює сам) і
  `requirements.txt` у корені — вміст показано о 22:28 (розділ 6.2).
- В'юха ще не підключена: `urlpatterns` у `config/urls.py` порожній.

### 3.4. `home` з версією і `product_list` — початок (викладач, 19:41)

![views.py, 19:41](img/products_views_2.png)

```python
from django.http import JsonResponse


def home(request):
    return JsonResponse({'message': 'Welcome to Web Routing Monitoring API!',
                         "version": "1.0",
                         "status": "running"})


def product_list(request):
    products = [
        {"id": 1, "name": "Laptop", "price": 1500},
        {"id": 2, "name": "Smartphone", "price": 800},
        {"id": 3, "name": "Monitor", "price": 400},
    ]
```

- `home` тепер схожа на **health-check** (розділ 0.4): `status: running`
  і `version` — по відповіді видно, що сервіс живий і яка версія
  викачена. Саме таку адресу смикає моніторинг / балансувальник nginx.
- `product_list` поки **без `return`** — дані захардкожені списком, БД
  не використовується. PyCharm підсвічує ⚠ (змінна `products` не
  використана); якщо зараз викликати — Django впаде: в'юха повернула
  `None` (`didn't return an HttpResponse object`).
- Лапки змішані: `'message'` в одинарних, решта — в подвійних (як у
  викладача; PEP 8 радить один стиль на файл).

### 3.5. `product_list` з `return` і `product_detail` — початок (викладач, 19:43)

![views.py, 19:43](img/products_views_3.png)

```python
def product_list(request):
    products = [
        {"id": 1, "name": "Laptop", "price": 1500},
        {"id": 2, "name": "Smartphone", "price": 800},
        {"id": 3, "name": "Monitor", "price": 400},
    ]
    return JsonResponse({
        "count": len(products),
        "products": products,
    })


def product_detail(request, product_id):
    products = {
        1: {"id": 1, "name": "Laptop", "price": 1500},
        2: {"id": 2, "name": "Smartphone", "price": 800},
        3: {"id": 3, "name": "Monitor", "price": 400},
    }
    product = products.get(product_id)
    if not product:
        return JsonResponse(
            {"error"}          # ← викладач ще дописує
        )
```

- `product_list`: список обгорнуто в словник `{"count", "products"}` —
  тому `safe=False` не потрібен (розділ 3.3), і є місце для `count`.
- `product_detail`: дані — **словник за id**, `dict.get(product_id)`
  повертає `None`, якщо такого id нема (без `KeyError`).
- `product_id` прийде з URL як **`int`** лише за конвертера
  `<int:product_id>`; з `<product_id>` буде рядок `'1'`, і `get('1')`
  не знайде ключ `1` — завжди «не знайдено».
- Рядок `{"error"}` поки — це **множина** (`set`), не словник;
  `JsonResponse` впаде з `TypeError`. Мабуть, буде
  `{"error": "Product not found"}, status=404`.

### 3.6. `product_detail` повністю: 404 (викладач, 19:46)

![views.py, 19:46](img/products_views_4.png)

```python
    product = products.get(product_id)
    if not product:
        return JsonResponse(
            {"error": "Product not found"},
            status=404,
        )
    return JsonResponse(product)
```

- `status=404` — правильний HTTP-код «не знайдено». Без нього було б
  `200` з текстом помилки: моніторинг (nginx-лог, Sentry, метрики 4xx)
  вважав би запит успішним.
- `data:` перед словником на скриншоті — **підказка PyCharm** (inlay
  hint з іменем параметра `JsonResponse(data, ...)`), у коді її нема.
- 404 у Sentry **не** потрапляє: це не виключення, а нормальна
  відповідь. Sentry ловить 500 (необроблені помилки).
- Курсор у викладача на рядку 42 — нижче є ще код, поки не показаний.

### 3.7. `product_search` — параметр з query string (викладач, 19:47)

![views.py, 19:47](img/products_views_5.png)

```python
def product_search(request):
    query = request.GET.get("q", "")
    return JsonResponse({
        "query": query,
        "message": f"Searching products by: {query}"
    })
```

Два способи передати значення у в'юху:

| | Частина шляху | Query string |
|---|---|---|
| Адреса | `/products/2/` | `/products/search/?q=laptop` |
| Звідки | аргумент в'юхи `product_id` (з `urls.py`, `<int:...>`) | `request.GET.get("q", "")` |
| Коли | **ідентифікатор** ресурсу — без нього адреса не має сенсу | **необов'язкові** фільтри, пошук, сортування, сторінка |
| Нема значення | URL не збігся → 404 від Django | повертається значення за замовчуванням `""` |

- `request.GET` — словник-подібний `QueryDict`; `.get("q", "")` не
  падає, якщо `q` нема (`request.GET["q"]` дав би `MultiValueDictKeyError`
  → 400).
- Значення з query string — **завжди рядок**: `?page=2` → `'2'`, треба
  `int(...)`.
- nginx пише query string у `access.log` (`GET /products/search/?q=...`)
  → пошукові запити видно в логах; не передавайте так паролі й токени.
- Пошук поки «фейковий» — лише повертає запит назад, без фільтрації
  списку.

### 3.8. `products/urls.py` — початок (викладач, 19:53)

![products/urls.py](img/products_urls.png)

```python
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home),
    path("products/", views.product_list),
    path("products/<int:product_id>", views.home),
    path("", views.home),
]
```

Викладач ще пише (курсор на рядку 8). Що видно зараз:

- `route:` перед рядками — підказка PyCharm (ім'я параметра), не код.
- `<int:product_id>` — **конвертер**: бере з адреси число і передає
  в'юсі як `int` (тому `products.get(product_id)` у 3.6 знаходить ключ
  `1`). `/products/abc` під шаблон не підійде → 404.
- Рядок 7 поки веде на `views.home`, а не на `views.product_detail` —
  мабуть, ще виправить.
- Рядок 8 — дубль `""` → `views.home`; схоже, заготовка під
  `product_search` (`"products/search/"`). Два однакові шляхи Django не
  забороняє, але спрацює **перший** — другий мертвий.
- `products/<int:product_id>` **без `/` в кінці**, а `products/` — зі
  слешем. Django-стиль — слеш у кінці всюди; з `APPEND_SLASH=True`
  запит `/products/2/` дасть 404, бо шаблон без слешу.
- Порядок важливий: якщо `products/search/` поставити **після**
  `products/<str:...>/`, пошук перехопить шаблон деталі. З `<int:...>`
  конфлікту нема — `search` не число.
- `products/urls.py` ще треба підключити в `config/urls.py` через
  `include(...)` — інакше ці шляхи Django не побачить.

### 3.9. Рядок 7 → `product_detail` (викладач, 19:54)

![urls.py, 19:54](img/products_urls_2.png)

```python
    path("products/<int:product_id>", views.product_detail),
```

Сірі підказки PyCharm над рядками (`/`, `/products/`,
`/products/{product_id}`) — **повна адреса**, яку PyCharm вирахував із
підключення в `config/urls.py`. Тобто `products/urls.py` у викладача
вже підключено до кореня (`include("products.urls")` з префіксом `""`),
хоч `config/urls.py` ще не показано. Над в'юхами — зворотне: `3 usages`
у `home` (рядки 5, 7, 8 до виправлення), `1 usage` у `product_list`.

### 3.10. `config/urls.py` — `include` (дописали самі, у стилі викладача)

Викладач файл не показав, але підказки PyCharm (3.9) кажуть, що
`products.urls` підключено до кореня:

```python
from django.urls import include, path

urlpatterns = [
    path("", include("products.urls")),
]
```

`include` — «далі шукай у цьому файлі»: Django відрізає префікс (тут
`""`) і передає решту адреси в `products/urls.py`. Як `location` у nginx:
одна точка входу, роздача по застосунках.

Перевірка через тестовий клієнт Django:

| Адреса | Статус | Відповідь |
|---|---|---|
| `/` | 200 | `{"message": "Welcome to ...", "version": "1.0", "status": "running"}` |
| `/products/` | 200 | `{"count": 3, "products": [...]}` |
| `/products/2` | 200 | `{"id": 2, "name": "Smartphone", "price": 800}` |
| `/products/9` | **404** JSON | `{"error": "Product not found"}` — наш `status=404` |
| `/products/2/` | **404** HTML | шаблон без кінцевого `/` — Django-сторінка «Page not found» |

Два різні 404: перший — **наша** в'юха (шлях знайдено, товару нема,
JSON); другий — **Django** (жоден шлях не підійшов, HTML-сторінка). Для
API це плутанина: клієнт чекає JSON, а отримує HTML.

### 3.11. Редирект: чому `/products` → `/products/`, а `/products/2/` → 404

**Редирект** — відповідь `301`/`302` із заголовком `Location: <нова
адреса>`; браузер сам іде за новою адресою.

Перевірка:

| Запит | Відповідь | Чому |
|---|---|---|
| `/products` | **301** → `Location: /products/` | `APPEND_SLASH=True` (за замовчуванням) + `CommonMiddleware` |
| `/products/2/` | **404** | редирект лише **додає** слеш, а не прибирає |
| `/products/2` | 200 | збігся з шаблоном без слешу |

Як працює `APPEND_SLASH`: адреса без `/` в кінці не збіглася з жодним
шаблоном → Django пробує ту саму адресу **зі** слешем → якщо вона є,
відповідає `301`. Тому правило Django: **усі шаблони зі слешем у
кінці** — тоді працюють обидва варіанти. Шаблон без слешу
(`products/<int:product_id>`) ламає це: `/products/2/` нікуди не веде.

Пастка з POST: на `POST /products` (без слешу) при `DEBUG=True` Django
падає з `RuntimeError` — тіло POST при редиректі втрачається.

Редирект у коді Django:

```python
from django.shortcuts import redirect


def old_products(request):
    return redirect("/products/")              # 302 — тимчасовий


def old_products_forever(request):
    return redirect("/products/", permanent=True)  # 301 — назавжди
```

| Код | Що значить | Коли |
|---|---|---|
| **301** | переїхало назавжди, браузер і Google запам'ятовують | зміна адреси, `http → https`, слеш |
| **302** | тимчасово | після логіну, після POST-форми («Post/Redirect/Get») |
| 307 / 308 | те саме, що 302 / 301, але **зберігають метод і тіло** POST | API |

Редирект у nginx (розділ 2) — ще до Django:

```nginx
server {
    listen 80;
    server_name example.com;
    return 301 https://$host$request_uri;     # усе з http → на https
}
```

Моніторинг: багато `301` в `access.log` — клієнти ходять старими
адресами або без слешу (зайвий запит кожного разу); ланцюжок
редиректів, що веде сам на себе, — помилка `ERR_TOO_MANY_REDIRECTS`
(часто: nginx робить https, а Django без `X-Forwarded-Proto` думає, що
http, і редиректить назад).

### 3.12. Редирект у Django — як використовують на практиці

**1. `redirect()` — головний спосіб** (`django.shortcuts`). Приймає три
види цілі:

```python
from django.shortcuts import get_object_or_404, redirect


def go_home(request):
    return redirect("/")                          # готова адреса


def go_list(request):
    return redirect("product_list")               # ім'я шляху → reverse()


def go_detail(request, product_id):
    return redirect("product_detail", product_id=product_id)  # ім'я + аргументи


def go_object(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return redirect(product)                      # модель → get_absolute_url()
```

Ім'я шляху — з `path(..., name="product_list")`. Перевага: змінили
адресу в `urls.py` — редиректи не ламаються (у нашому `products/urls.py`
`name=` поки нема).

**2. Post/Redirect/Get (PRG)** — найчастіший випадок: після успішного
POST-запиту форми — редирект, а не HTML.

```python
def product_create(request):
    form = ProductForm(request.POST or None)
    if form.is_valid():
        product = form.save()
        return redirect("product_detail", product_id=product.id)
    return render(request, "products/form.html", {"form": form})
```

Навіщо: без редиректу F5 у браузері повторить POST → товар створиться
двічі.

**3. CBV — `success_url`**:

```python
from django.urls import reverse_lazy
from django.views.generic import CreateView


class ProductCreateView(CreateView):
    model = Product
    fields = ["name", "price"]
    success_url = reverse_lazy("product_list")
```

`reverse_lazy`, а не `reverse` — атрибут класу обчислюється при імпорті,
коли `urls.py` ще не завантажено.

**4. `RedirectView` — редирект прямо в `urls.py`**, без в'юхи:

```python
from django.views.generic import RedirectView

urlpatterns = [
    path("catalog/", RedirectView.as_view(url="/products/", permanent=True)),
]
```

Стара адреса після перейменування — 301 на нову.

**5. Логін** — Django редиректить сам:

```python
# settings.py
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"
```

`@login_required` → гість іде на `/accounts/login/?next=/orders/`, після
входу — назад на `next`.

**6. Нижній рівень** — класи відповіді:

```python
from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect

return HttpResponseRedirect("/products/")            # 302
return HttpResponsePermanentRedirect("/products/")   # 301
```

`redirect()` усередині робить саме це.

Пастки:
- **Open redirect**: `redirect(request.GET["next"])` — зловмисник дає
  посилання `?next=https://evil.com`, користувач після логіну опиняється
  на фішинговому сайті. Перевіряти:
  `url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()})`.
- **Забули `return`**: `redirect(...)` без `return` нічого не робить —
  в'юха піде далі.
- **В API (DRF, JSON)** редиректи зазвичай не роблять: клієнт — не
  браузер. Після створення — `201 Created` і JSON нового об'єкта.

1С: `redirect()` — як `ПерейтиПоНавигационнойСсылке()` / відкрити форму
нового документа після запису; PRG — як «Записать и закрыть»: після
запису форма закривається, повторне натискання не створює дубль.

### 3.13. `products/urls.py` повністю: `app_name`, `name=`, пошук (викладач, 20:08)

![urls.py, 20:08](img/products_urls_3.png)

```python
from django.urls import path
from . import views

app_name = 'products'

urlpatterns = [
    path("", views.home, name="home"),
    path("products/", views.product_list, name="list"),
    path("products/search/", views.product_search, name="search"),

    path("products/<int:product_id>", views.product_detail, name="detail"),
]
```

- **`name=`** — ім'я шляху для `reverse()` / `redirect()` / `{% url %}`
  (розділ 3.12): адресу пишемо в одному місці.
- **`app_name = 'products'`** — **простір імен** (namespace). Імена
  короткі (`list`, `detail`), бо повне ім'я — `products:detail`:

```python
reverse("products:detail", args=[2])   # '/products/2'
reverse("products:search")             # '/products/search/'
redirect("products:list")
reverse("detail")                      # NoReverseMatch — без простору імен не знайде
```

  Без `app_name` два застосунки з `name="list"` конфліктували б.
- Рядок 8 із дублем `""` (3.8) став `products/search/` → `product_search`.
- `products/search/` стоїть **перед** `products/<int:...>` — з `<int:>`
  конфлікту й так нема, але звичка правильна: конкретні шляхи — вище
  шаблонних.

Перевірка:

| Запит | Відповідь |
|---|---|
| `/products/search/?q=laptop` | 200 `{"query": "laptop", "message": "Searching products by: laptop"}` |
| `/products/search/` | 200 `{"query": "", ...}` — `q` нема, спрацював `""` за замовчуванням |

### 3.14. `routing_demo` — `reverse()` за іменами (викладач, 20:16)

![routing_demo](img/routing_demo.png)

```python
from django.http import JsonResponse
from django.urls import reverse

...


def routing_demo(request):
    urls = {
        "home": reverse("products:home"),
        "product_list": reverse("products:list"),
        "product_search": reverse("products:search"),
        "product_detail": reverse("products:detail", kwargs={"product_id": 10}),
    }
    return JsonResponse({
        "message": "URL Routing Demo",
        "generated_urls": urls,
    })
```

Імпорт `from django.urls import reverse` на екрані згорнутий, але номери
рядків зсунулись на 1 (`home` — рядок 5) — отже, він другий рядок.

`reverse()` — **зворотна дорога**: не «адреса → в'юха», а «ім'я → адреса».
Результат (перевірено):

```json
{"message": "URL Routing Demo",
 "generated_urls": {"home": "/",
                    "product_list": "/products/",
                    "product_search": "/products/search/",
                    "product_detail": "/products/10"}}
```

- `kwargs={"product_id": 10}` — значення для `<int:product_id>`; ім'я
  ключа = ім'я в шаблоні. Можна й `args=[10]`.
- Товару 10 нема — `reverse` це **не перевіряє**, він лише будує
  адресу; 404 буде вже при запиті.
- `viewname:` на скриншоті — підказка PyCharm (ім'я параметра).
- `/products/10` — без слешу, бо так у шаблоні (3.8).
- Над `routing_demo` нема сірої підказки з адресою — в'юху ще не
  підключено в `products/urls.py`.
- У шаблонах те саме робить `{% url 'products:detail' product_id=10 %}`.

### 3.15. `routing_demo` у `products/urls.py`

Викладач додав шлях — адресу й ім'я ми вгадали, на екрані 20:25
(розділ 3.16) у нього так само:

```python
    path("routing-demo/", views.routing_demo, name="routing_demo"),
```

`GET /routing-demo/` → 200, JSON з розділу 3.14. Тепер у в'юхи є ім'я
`products:routing_demo` — і її саму можна знайти через `reverse`.

### 3.16. `runserver`, слеш у `detail`, `resolve_demo` (викладач, 20:21–20:25)

![resolve_demo](img/resolve_demo.png)

Викладач запустив сервер (`python .\manage.py runserver`) — у нього
теж **Django 5.2.19**, як у нашому venv. Лог:

```
"GET /routing-demo/ HTTP/1.1" 200 168
Not Found: /favicon.ico
"GET /favicon.ico HTTP/1.1" 404 3520
```

- `200 168` — статус і **розмір відповіді в байтах**. Так само пише
  `access.log` nginx — це перший інструмент моніторингу.
- `favicon.ico` 404 — браузер сам просить іконку вкладки; нешкідливо,
  але засмічує логи. На проді іконку віддає nginx як статику.
- `WARNING: This is a development server...` — `runserver` лише для
  розробки; на проді — gunicorn (WSGI) або uvicorn (ASGI), розділи 1–2.

**Виправлення в `urls.py`** — у `detail` з'явився слеш у кінці (і
зник порожній рядок перед ним):

```python
    path("products/<int:product_id>/", views.product_detail, name="detail"),
```

Тепер, як у розділі 3.11: `/products/2/` → 200, а `/products/2` →
**301** на `/products/2/` (`APPEND_SLASH`).

**`resolve_demo`** — `resolve()`, протилежність `reverse()`:

```python
from django.urls import reverse, resolve

...


def resolve_demo(request):
    path_to_resolve = '/products/15/'
    match = resolve(path_to_resolve)
    return JsonResponse({
        'path': path_to_resolve,
        'view_name': match.view_name,
        'url_name': match.url_name,
        'namespace': match.namespace,
        'kwargs': match.kwargs
    })
```

Результат (перевірено):

```json
{"path": "/products/15/", "view_name": "products:detail",
 "url_name": "detail", "namespace": "products",
 "kwargs": {"product_id": 15}}
```

| | `reverse()` | `resolve()` |
|---|---|---|
| Вхід | ім'я + аргументи | адреса |
| Вихід | рядок-адреса | `ResolverMatch`: в'юха, ім'я, namespace, `kwargs` |
| Не знайдено | `NoReverseMatch` | `Resolver404` |
| Навіщо | посилання, редиректи | тести («ця адреса веде на цю в'юху»), middleware, логування, моніторинг |

- `kwargs` — `{"product_id": 15}`, **число**: конвертер `<int:>` уже
  відпрацював.
- Імпорт `resolve` дописано в рядок 2 — номери функцій не зсунулись
  (`routing_demo` так само на 46).
- Саме `resolve()` робить Django на **кожен** запит: бере
  `request.path`, знаходить в'юху. Те саме доступне в
  `request.resolver_match` — у middleware моніторингу так пишуть у
  метрики `url_name` (`products:detail`), а не сирий шлях з id —
  інакше кожен товар став би окремим рядком статистики.
- `resolve_demo` у `urls.py` ще нема (над функцією нема підказки).

`resolve_demo` у `products/urls.py` (за аналогією з `routing-demo/`;
екрана нема):

```python
    path("resolve-demo/", views.resolve_demo, name="resolve_demo"),
```

`GET /resolve-demo/` → 200, JSON вище.

### 3.17. `config/urls.py` викладача — з адмінкою (викладач, 20:29)

![config/urls.py](img/config_urls.png)

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", include("products.urls")),
]
```

- Наш `include` (розділ 3.10) збігся, різниця — порядок імпорту
  (`path, include`) і рядок `admin/`.
- Адмінку повернули й у себе: `'django.contrib.admin'` першим у
  `INSTALLED_APPS` + `migrate` (таблиці `admin_logentry`).
  `/admin/` → **302** на `/admin/login/?next=/admin/` — редирект на
  логін (розділ 3.12, п. 5).
- Лог викладача `"GET /resolve-demo/ HTTP/1.1" 200 134` — у нас теж
  **134 байти**: адреса `resolve-demo/` і в'юха збігаються.
- `products/urls.py changed, reloading` — **StatReloader**: `runserver`
  сам перезапускається при збереженні `.py`. gunicorn на проді так не
  робить — після деплою його перезапускають.
- Порядок у `config/urls.py`: `admin/` перед `""` — `include("products.urls")`
  з порожнім префіксом підхоплює все, тому конкретні префікси — вище.

### 3.18. `include()` — як працює (пояснення викладача, 20:30)

`include()` — «решту адреси шукай в іншому `urls.py`». Головний
`config/urls.py` — як **зміст книги**: розділи (застосунки), а сторінки
кожного розділу — у його власному `urls.py`.

**Як Django розбирає адресу** `/shop/products/2/` при

```python
# config/urls.py
urlpatterns = [
    path('admin/', admin.site.urls),
    path("shop/", include("products.urls")),
]
```

```
/shop/products/2/
 │
 ├─ 'admin/'  — не збіглося
 └─ 'shop/'   — збіглося → ВІДРІЗАЄ "shop/" → у products/urls.py іде "products/2/"
                   ├─ ""                   — ні (тільки порожній рядок)
                   ├─ "products/"          — ні (не до кінця)
                   ├─ "products/search/"   — ні
                   └─ "products/<int:product_id>/" → product_detail(request, product_id=2)
```

1. Перевіряє шаблони **згори вниз**, перший збіг виграє.
2. На `include` — **відрізає** збіглу частину і передає залишок у
   вкладений `urls.py` (і так скільки завгодно рівнів).
3. Нічого не збіглося ніде → 404.

У нас префікс `""` → адреси застосунку без додатків (`/products/2/`).
Змінимо на `"shop/"` — усі адреси застосунку стануть `/shop/...`, а
`products/urls.py` не міняємо. А `reverse("products:detail", ...)` сам
видасть `/shop/products/2/` — тому в коді й шаблонах пишуть **імена**,
не адреси (3.13–3.14).

**Три форми `include`:**

```python
path("", include("products.urls")),                     # рядок — модуль; namespace з app_name
path("api/", include(("products.urls", "products"))),   # кортеж (модуль, app_name)
path("api/", include("products.urls", namespace="api_v1")),  # свій namespace — коли один
                                                             # застосунок підключено двічі
```

Приклад двох версій API на одному коді:

```python
urlpatterns = [
    path("api/v1/", include("products.urls", namespace="v1")),
    path("api/v2/", include("products.urls", namespace="v2")),
]
# reverse("v1:detail", args=[2]) → /api/v1/products/2/
# reverse("v2:detail", args=[2]) → /api/v2/products/2/
```

**Можна й список шаблонів** без окремого файлу:

```python
extra = [
    path("routing-demo/", views.routing_demo),
    path("resolve-demo/", views.resolve_demo),
]

urlpatterns = [
    path("demo/", include(extra)),     # /demo/routing-demo/, /demo/resolve-demo/
]
```

**Префікс з параметром** — аргумент іде у **всі** в'юхи всередині:

```python
path("shops/<int:shop_id>/", include("products.urls"))
# /shops/7/products/2/ → product_detail(request, shop_id=7, product_id=2)
#                         ↑ в'юха мусить приймати shop_id, інакше TypeError
```

Пастки:

| Пастка | Що буде |
|---|---|
| `path("", include(...))` **вище** `admin/` | для `/admin/` спершу перебирається весь `products/urls.py`; якщо там є щось на зразок `<str:slug>/` — перехопить адмінку |
| префікс без слешу `path("shop", include(...))` | `shop` + `products/` = `/shopproducts/` |
| `$` у кінці префікса (`re_path(r'^shop/$', include(...))`) | залишок адреси нічому не відповідає — include не працює |
| два застосунки з однаковим `app_name` | `reverse` знайде лише один — namespace мають бути унікальні |

**Зв'язок з nginx (розділ 2):** `include` — це `location` на рівні
Django.

```
nginx:   location /api/    → gunicorn :8000     location /static/ → диск
Django:  path("admin/", ...)                    path("", include("products.urls"))
```

nginx ділить запити між **програмами**, `include` — між **застосунками
всередині Django**. Принцип однаковий: перевірка префікса → передати далі.

1С: `include` — як **підсистема** в командному інтерфейсі: верхній
рівень знає лише розділи («Продажі», «Склад»), а склад розділу
описано в самій підсистемі; перенесли об'єкт в іншу підсистему — меню
змінилось, сам об'єкт — ні.

### 3.19. Префікс `products/` винесено в `include` (викладач, 20:45)

![products/urls.py з префіксом](img/products_urls_prefix.png)

Викладач показав `include` на практиці: префікс `products/` прибрано з
кожного шляху і поставлено **один раз** у `config/urls.py`.

```python
# config/urls.py
urlpatterns = [
    path('admin/', admin.site.urls),
    path("products/", include("products.urls")),
]
```

```python
# products/urls.py
urlpatterns = [
    # path("", views.home, name="home"),
    path("", views.product_list, name="list"),
    path("search/", views.product_search, name="search"),
    path("<int:product_id>/", views.product_detail, name="detail"),
    path("routing-demo/", views.routing_demo, name="routing-demo"),
    path("products/resolve-demo/", views.resolve_demo, name="resolve-demo"),
]
```

`config/urls.py` на екрані не видно — префікс видно з підказок PyCharm
(`/products/`, `/products/search/` над шляхами).

Що стало з адресами (перевірено):

| Адреса | Статус | Чому |
|---|---|---|
| `/` | **404** | `home` закоментовано, у корені нічого нема |
| `/products/` | 200 | `"products/"` + `""` |
| `/products/2/` | 200 | `"products/"` + `"<int:product_id>/"` |
| `/products/search/?q=tv` | 200 | |
| `/products/routing-demo/` | **500** | `routing_demo` усе ще робить `reverse("products:home")` → `NoReverseMatch` |
| `/products/resolve-demo/` | **404** | шлях — `products/resolve-demo/` усередині include |
| `/products/products/resolve-demo/` | 200 | префікс подвоївся — підказка PyCharm так і пише |

Висновки:
- **Подвійний префікс** `/products/products/resolve-demo/` — у рядку 12
  забули прибрати `products/`. Типова помилка при перенесенні префікса в
  `include`. У лозі викладача `GET /products/resolve-demo/ 200` — запит
  був **до** збереження цієї зміни.
- **Закоментували шлях — зламали `reverse`**: усі `reverse("products:home")`
  (у `routing_demo`) тепер падають з 500. Саме такі помилки ловить Sentry
  (розділ 2.2): 404 — норма, 500 — алерт.
- Імена тепер через дефіс (`routing-demo`, `resolve-demo`) — для
  `reverse("products:routing-demo")` це нормально, ім'я — просто рядок.
- `resolve_demo` розбирає `'/products/15/'` — після переносу ця адреса
  така сама (`products/` + `15/`), тому відповідь не змінилась.
- `views.py changed, reloading` у терміналі — викладач щось міняв у
  `views.py`; що саме — на екрані не видно.

### 3.20. Кілька застосунків і префікси (пояснення викладача, 20:50)

Проєкт Django = **кілька застосунків** (`startapp`), кожен — своя
предметна область зі своїми моделями, в'юхами і **своїм `urls.py`**.
Головний `config/urls.py` лише роздає **префікси**:

```python
# config/urls.py
urlpatterns = [
    path('admin/', admin.site.urls),
    path("products/", include("products.urls")),
    path("orders/", include("orders.urls")),
    path("users/", include("users.urls")),
    path("api/", include("api.urls")),
    path("", include("pages.urls")),       # головна, «про нас» — останнім
]
```

```
web_routing_monitoring/
├── config/urls.py        ← зміст: префікс → застосунок
├── products/urls.py      ← "", "search/", "<int:product_id>/"
├── orders/urls.py        ← "", "<int:order_id>/", "create/"
└── users/urls.py         ← "login/", "profile/"
```

Повна адреса = **префікс з `config/urls.py` + шлях із застосунку**:

| Застосунок | Префікс | Шлях у застосунку | Повна адреса |
|---|---|---|---|
| products | `products/` | `<int:product_id>/` | `/products/2/` |
| orders | `orders/` | `<int:order_id>/` | `/orders/2/` |
| users | `users/` | `login/` | `/users/login/` |

Обидва застосунки мають шлях `<int:...>/` і ім'я `detail` — конфлікту
нема завдяки **префіксам** (різні адреси) і **`app_name`** (різні імена):
`reverse("products:detail", ...)` → `/products/2/`,
`reverse("orders:detail", ...)` → `/orders/2/`.

**Навіщо префікс у `config`, а не в кожному шляху застосунку** (те, що
викладач зробив у 3.19):

- застосунок **не знає**, де його підключать → можна перенести в інший
  проєкт або підключити під `shop/` чи `api/v1/` без правок;
- змінити адресу всього розділу — **один рядок** у `config/urls.py`;
- у `products/urls.py` не повторюється `products/` у кожному рядку
  (і не буде `/products/products/...`, як у рядку 12 у 3.19).

**Префікси та nginx** — та сама ідея на рівень вище:

```
https://example.com/api/products/2/
         │          │   │         │
         │          │   │         └─ products/urls.py:  "<int:product_id>/"
         │          │   └─────────── config/urls.py:    "products/" → include
         │          └─────────────── nginx: location /api/ → gunicorn :8000
         └────────────────────────── домен
```

Якщо nginx **відрізає** `/api/` (`proxy_pass http://127.0.0.1:8000/;` зі
слешем у кінці), Django бачить `/products/2/`; якщо **ні** (без слешу) —
бачить `/api/products/2/`, і в `config/urls.py` потрібен префікс `api/`.
Неузгодженість → усі запити 404. Для `reverse()` Django має знати
зовнішній префікс: `FORCE_SCRIPT_NAME = "/api"` у `settings.py`.

**Моніторинг по префіксах:** у `access.log` / метриках одразу видно,
який застосунок навантажений або падає — `5xx` на `/orders/` = проблема
в замовленнях, а не «сайт не працює». Це ще одна причина ділити адреси
префіксами за застосунками.

Порядок у `config/urls.py`: конкретні префікси — вгорі, `""` (корінь)
— **останнім**, інакше корінь із загальними шаблонами перехопить чужі
адреси (3.18).

1С: застосунок з префіксом — як **HTTP-сервіс** зі своїм `КорневойURL`:
`/hs/products/...`, `/hs/orders/...` — кожен сервіс сам описує свої
шаблони URL, а публікація задає спільну частину
`http://сервер/база/hs/`.

### 3.21. Від чого залежить швидкість маршрутизації (питання на занятті)

**Як Django шукає шлях:** для кожного запиту перебирає `urlpatterns`
**згори вниз** і для кожного шаблону робить перевірку регулярним
виразом (`path()` усередині теж перетворюється на regex). Перший збіг —
стоп. Тобто це **лінійний пошук**.

На `include` — перевіряється **лише префікс**. Не збігся → весь
вкладений `urls.py` **пропускається цілком**. Тому `include` перетворює
довгий список на **дерево**, і пошук стає швидшим.

Заміри на нашому проєкті (`resolve()`, Django 5.2):

| Що | Час |
|---|---|
| `/products/`, `/products/2/`, `/admin/` у нашому проєкті | **7–9 мкс** |
| 1000 шляхів **плоским списком**, шуканий — останній | **406 мкс** |
| ті самі 1000 шляхів через `include` (50 префіксів × 20) | **54 мкс** — у 7,5 раза швидше |

У плоскому списку для останнього шляху — 1000 перевірок; у дереві —
до 50 префіксів + до 20 шляхів усередині = до 70.

**Від чого залежить:**

| Фактор | Чому |
|---|---|
| **Кількість шаблонів до збігу** | лінійний перебір: кожен зайвий шаблон — ще одна перевірка regex |
| **Групування через `include`** | префікс відсікає цілі гілки (див. замір) |
| **Порядок** | популярні адреси (`api/`, `products/`) — вище, рідкісні (`admin/`, `about/`) — нижче; `""` — останнім |
| **Складність regex** у `re_path` | `.*`, вкладені `(a+)+` — повільно, у гіршому разі катастрофічний бектрекінг |
| **Конвертери** | `int`, `slug` — дешево; **свій конвертер** з `to_python()`, що лізе в БД, — запит до БД на **кожну** перевірку шляху |
| **404** | найдорожчий випадок: щоб сказати «нема», Django перебирає **все** дерево |

Що **не** впливає: кількість застосунків як така, довжина `urls.py`
без запитів до нього (дерево компілюється й кешується **один раз** при
першому запиті — `get_resolver()` з `lru_cache`; `reverse()` теж
кешує свою таблицю).

**Масштаб:** 8 мкс на маршрутизацію проти 1–50 **мс** на запит до БД
чи чужий API — у 100–1000 разів менше. На реальну швидкість сайту
маршрутизація майже не впливає; `include` потрібен передусім для
**порядку в коді**, а швидкість — приємний бонус. Що гальмує насправді,
показує моніторинг (Sentry Performance, розділ 2.2; час відповіді в
логах nginx `$request_time`).

Пастка: бот, що сканує сайт (`/wp-admin/`, `/.env`, `/phpmyadmin/`),
генерує тисячі **404** — кожен перебирає всі шаблони. Такі запити краще
відсікати ще в **nginx** (`location ~ \.php$ { return 404; }`), не
доходячи до Python.

### 3.22. Кешування і маршрутизація (пояснення викладача, 20:55)

Кешування в цій схемі — на **чотирьох рівнях**, від самого Django до
браузера (детально Redis-кеш — урок 29).

```
browser ──► nginx ──► gunicorn ──► Django: resolve() ──► в'юха ──► БД
  ④ кеш     ③ proxy_cache          ① кеш маршрутів     ② cache_page / Redis
  браузера
```

**① Django сам кешує маршрути** (нічого налаштовувати не треба):

| Що | Коли будується | Де |
|---|---|---|
| дерево `urlpatterns` (`URLResolver`) | при **першому** запиті | `get_resolver()` з `functools.lru_cache` |
| скомпільовані regex шаблонів | при першій перевірці | атрибут шаблону, далі повторно використовується |
| таблиця для `reverse()` (ім'я → шаблон) | при першому `reverse()` | `_reverse_dict`, `_namespace_dict` |

Тому 8 мкс із розділу 3.21 — це вже «гарячий» варіант: `urls.py`
імпортується й компілюється **один раз** на процес gunicorn. Наслідок:
змінили `urls.py` на проді — без **перезапуску** gunicorn нічого не
зміниться (у `runserver` це робить StatReloader, 3.17).

**② Кеш відповіді в'юхи — `cache_page`**, можна прямо в `urls.py`:

```python
from django.views.decorators.cache import cache_page

urlpatterns = [
    path("", cache_page(60)(views.product_list), name="list"),
    path("<int:product_id>/", cache_page(60 * 5)(views.product_detail), name="detail"),
]
```

або декоратором над в'юхою:

```python
@cache_page(60)
def product_list(request):
    ...
```

- Ключ кешу — **повна адреса** з query string: `/products/2/` і
  `/products/3/` — різні записи; `?q=tv` і `?q=pc` — теж.
- Друге звернення протягом 60 с: маршрутизація ще є, але в'юха і БД
  **не викликаються**.
- Де лежить — `CACHES` у `settings.py` (Redis, урок 29).
- Не кешувати: пошук із безліччю варіантів `q`, сторінки користувача
  (кошик, профіль), POST — і будь-що, де дані мають бути свіжими.

**③ Кеш на nginx — `proxy_cache`**: відповідь Django зберігається на
диску nginx, повторний запит **навіть не доходить до gunicorn**.

```nginx
proxy_cache_path /var/cache/nginx keys_zone=api:10m max_size=1g inactive=10m;

server {
    location /products/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_cache api;
        proxy_cache_valid 200 1m;           # успішні відповіді — 1 хв
        proxy_cache_valid 404 10s;
        add_header X-Cache-Status $upstream_cache_status;   # HIT / MISS
    }

    location /static/ {
        alias /app/staticfiles/;
        expires 30d;                         # → ④ браузер тримає 30 днів
    }
}
```

**④ Кеш браузера** — заголовки відповіді: `Cache-Control: max-age=60`,
`ETag`, `Last-Modified`. Браузер сам не просить сторінку знову або
питає «чи змінилось?» → `304 Not Modified` без тіла. `cache_page` ставить
`Cache-Control: max-age` автоматично.

| Рівень | Що економить | Де скидати |
|---|---|---|
| ① маршрути | розбір `urls.py` | перезапуск gunicorn |
| ② `cache_page` / Redis | в'юху й БД | `cache.clear()`, `cache.delete(key)` |
| ③ nginx `proxy_cache` | Python цілком | видалити файли кешу / `proxy_cache_bypass` |
| ④ браузер | мережу | новий URL файлу (`style.css?v=2`, `ManifestStaticFilesStorage`) |

**Моніторинг кешу:** `X-Cache-Status: HIT/MISS` у заголовку і в
`access.log` nginx, частка HIT (hit ratio) — головна метрика;
`$request_time` різко падає на HIT. Низький hit ratio = кеш не працює
(ключі щоразу різні, занадто малий час життя).

Пастка: закешували в'юху → змінили ціну в БД → користувачі ще хвилину
бачать стару. Чим вищий рівень кешу (③, ④), тим важче скинути —
кешувати там лише те, що може бути трохи застарілим.

1С: ① — як кеш метаданих конфігурації (після оновлення конфігурації
потрібен перезапуск сеансів); ② — **модуль з повторним використанням
значень** («На время вызова» / «На время сеанса»); ④ — кеш тонкого
клієнта.

### 3.23. Middleware — де воно в маршрутизації і навіщо для моніторингу (викладач, 21:00)

**Middleware** — шар, через який проходить **кожен** запит до в'юхи і
кожна відповідь після неї (основи — урок 17). Список — `MIDDLEWARE` у
`settings.py`, виконується **згори вниз** на запит і **знизу вгору** на
відповідь — як цибуля.

```
запит  ──► SecurityMiddleware ──► SessionMiddleware ──► CommonMiddleware ──► ... ──► resolve() ──► в'юха
відповідь ◄──────────────────────────────────────────────────────────────────────────────────────┘
```

Де маршрутизація: `resolve()` викликається **після** `__call__`-частини
middleware до `get_response`, але **до** `process_view`. Тому:

| Хук | Що вже відомо |
|---|---|
| `__call__` до `get_response(request)` | лише `request.path` — в'юху ще не знайдено |
| `process_view(request, view_func, view_args, view_kwargs)` | маршрут знайдено: в'юха і `kwargs` (`product_id`) |
| `__call__` після `get_response` | відповідь (`status_code`) + `request.resolver_match` |
| `process_exception(request, exception)` | в'юха впала — тут чіпляється Sentry (розділ 2.2) |

Уже знайоме з маршрутизації:
- `CommonMiddleware` робить **редирект `APPEND_SLASH`** (`/products` →
  `/products/`, розділ 3.11) — це не `urls.py`, а middleware.
- `LocaleMiddleware` може додавати префікс мови (`/uk/products/`).

**Middleware моніторингу — час запиту:**

```python
# products/middleware.py
import logging
import time

logger = logging.getLogger(__name__)


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        duration_ms = (time.perf_counter() - start) * 1000

        match = request.resolver_match
        route = match.view_name if match else 'not_found'
        logger.info(
            '%s %s -> %s [%s] %.1f ms',
            request.method, request.path, response.status_code,
            route, duration_ms,
        )
        response['X-Response-Time-ms'] = f'{duration_ms:.1f}'
        return response
```

```python
# settings.py
MIDDLEWARE = [
    'products.middleware.RequestTimingMiddleware',   # першим — міряє все, разом з іншими middleware
    'django.middleware.security.SecurityMiddleware',
    ...
]
```

Лог:

```
GET /products/2/ -> 200 [products:detail] 3.4 ms
GET /products/9/ -> 404 [products:detail] 2.1 ms
GET /wp-admin/   -> 404 [not_found] 0.9 ms
```

- `view_name` (`products:detail`), а не `request.path` — щоб
  `/products/1/`, `/products/2/`, ... були **одним** рядком статистики
  (3.16). З цього рядка Prometheus робить метрики «запитів за хвилину»
  і «середній час» по кожному маршруту.
- `resolver_match` = `None`, якщо шлях не знайдено (404 від Django).
- Заголовок `X-Response-Time-ms` видно в браузері (F12 → Network) і в
  `access.log` nginx (`$upstream_http_x_response_time_ms`).

**Порядок важливий:**
- таймер **першим** — міряє і роботу інших middleware;
- `cache_page` / `UpdateCacheMiddleware` (3.22) — на кеш-HIT в'юха не
  викликається, тож `process_view` не спрацює, а `__call__` спрацює;
- middleware, що відповідає **сам** (не викликає `get_response`) —
  наприклад, блокує IP, — зупиняє ланцюжок: далі ні маршрутизації, ні
  в'юхи.

Пастка: middleware виконується на **кожен** запит (і на статику при
`runserver`) — жодних запитів до БД чи HTTP-викликів усередині, інакше
сповільнюється весь сайт. Важке — у Celery (урок 30).

1С: middleware — як **обробник події** `ПередНачаломРаботыСистемы` /
підписка на подію `ПередЗаписью` для всіх документів: код, що
виконується для **всіх** об'єктів (запитів), а не для одного; в
HTTP-сервісі — спільна процедура, яку викликає кожен обробник шаблону.


---

## 4. NGINX на Windows (викладач, 21:19–21:54)

Друга половина заняття — підняти **справжню схему з розділу 2** на
комп'ютері: nginx на порту **80** → Django (`runserver`) на **8000**.

### 4.1. Що відбувалось — по хвилинах

| Час | Що робив викладач | Що важливо |
|---|---|---|
| 21:19 | відкрив новий термінал `Local (2)` | Django (`runserver`) живе в першому терміналі — його не зупиняють, nginx запускають **поруч** |
| 21:23 | у `Downloads\nginx-1.30.8` — папки `src`, `man`, файли `configure`, `CHANGES`, `README.md` | це **вихідний код** nginx (для збирання на Linux), а не програма. `nginx.exe` там нема |
| 21:29 | `curl.exe -i http://localhost/` → `curl.exe is not recognized` | на його Windows нема `curl.exe` (зазвичай є в `C:\Windows\System32` з Windows 10 1803). Замінник — браузер або `Invoke-WebRequest http://localhost/` |
| 21:30 | `python .\task_monito...` у папці `web_routing_monitoring` | рядок з уроку 30 з історії терміналу — у цьому проєкті такого файлу нема |
| 21:47 | `Downloads\nginx-1.31.10\nginx-1.31.10\` — `Test-Path ...\nginx.exe` → `True` | тепер **Windows-збірка** (zip з nginx.org, розділ «nginx/Windows»); папка подвійна, бо zip розпаковано в папку з тією ж назвою |
| 21:47–21:54 | по колу `.\nginx.exe -t` → `syntax is ok / test is successful`, `.\nginx.exe -s reload` | цикл роботи з nginx: **правка конфігу → `-t` → `-s reload`** |

![nginx source 1.30.8](img/nginx_source_1308.png)

![curl.exe not found](img/curl_not_found.png)

![nginx -t і reload](img/nginx_t_reload.png)

### 4.2. Команди nginx (Windows)

```powershell
cd C:\Users\User\Downloads\nginx-1.31.10\nginx-1.31.10
start nginx               # запустити у фоні (просто .\nginx.exe тримає термінал)
.\nginx.exe -t            # перевірити конфіг, нічого не запускає
.\nginx.exe -s reload     # перечитати конфіг БЕЗ зупинки (старі з'єднання доживають)
.\nginx.exe -s stop       # зупинити одразу
.\nginx.exe -s quit       # зупинити акуратно (дочекатися запитів)
tasklist /fi "imagename eq nginx.exe"   # чи запущено (master + worker)
```

- `-t` — **завжди перед** `reload`: якщо в конфігу помилка, `reload` її
  не прийме і залишить старий конфіг, але помилку видно лише в
  `logs\error.log`. `-t` пише її одразу в термінал, з номером рядка.
- `-s reload` працює, лише якщо nginx **уже запущено** (`start nginx`);
  інакше — `nginx: [error] OpenEvent(...) failed`.
- Порт 80 на Windows може бути зайнятий (IIS, `System`) —
  `netstat -ano | findstr :80`.

### 4.3. Конфіг `conf\nginx.conf` (викладач, Блокнот, ~21:50)

![nginx.conf у Блокноті](img/nginx_conf_notepad.png)

На скриншоті конфіг **у процесі правки**: викладач вставляв рядки й ще
не дописав (`proxy_set_header http://127.0.0.1:8000;` і три `proxy_pass`
поспіль — це чернетка; `-t` на такому впав би). Робочий варіант того,
що він збирав (блок `location /static/` на екрані не потрапив — видно
лише результат, розділ 5.5):

```nginx
http {
    ...
    server {
        listen       80;
        server_name  localhost;

        #access_log  logs/host.access.log  main;

        location /static/ {
            alias C:/Users/User/PycharmProjects/web_routing_monitoring/staticfiles/;
        }

        location / {
            proxy_pass http://127.0.0.1:8000;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

| Рядок | Що робить |
|---|---|
| `listen 80` | nginx слухає порт 80 → у браузері просто `http://localhost/` |
| `server_name localhost` | для якого домену цей блок |
| `location /` | **усе**, що не підійшло під інші `location` → у Django |
| `proxy_pass http://127.0.0.1:8000` | куди передати: `runserver` / gunicorn |
| `proxy_set_header Host $host` | Django бачить `localhost`, а не `127.0.0.1:8000` (`ALLOWED_HOSTS`) |
| `X-Real-IP`, `X-Forwarded-For` | справжній IP клієнта (інакше Django бачить лише IP nginx) |
| `X-Forwarded-Proto` | був http чи https (розділ 2, пастки) |
| `location /static/` + `alias` | файли з папки `staticfiles` — **без** Django (розділ 5) |

Синтаксис: кожна директива закінчується `;`, блоки — `{ }`, коментар
`#`. Забута `;` — найчастіша помилка. Шляхи на Windows — через `/`
(`C:/Users/...`); `alias` закінчується `/`, якщо `location` закінчується `/`.

Найдовший збіг виграє: запит `/static/products/css/style.css` підходить
і під `/`, і під `/static/` — nginx бере **довший** префікс `/static/`.

### 4.4. Пастка: nginx запустили не з його папки (22:10)

![nginx з чужої папки](img/nginx_wrong_dir.png)

Викладач був у `...\web_routing_monitoring\staticfiles` і запустив nginx
за **повним шляхом**:

```
PS ...\staticfiles> C:\Users\User\Downloads\nginx-1.31.10\nginx-1.31.10\nginx.exe -s reload
nginx: [alert] could not open error log file: CreateFile() "logs/error.log" failed (3: The system cannot find the path specified)
[emerg] CreateFile() "C:\Users\User\PycharmProjects\web_routing_monitoring\staticfiles/conf/nginx.conf" failed
```

nginx на Windows шукає `conf\nginx.conf` і `logs\` **відносно поточної
папки**, а не папки з `nginx.exe`. Тому:

```powershell
cd C:\Users\User\Downloads\nginx-1.31.10\nginx-1.31.10\   # спершу в його папку
.\nginx.exe -t
.\nginx.exe -s reload
# або явно вказати префікс:
nginx.exe -p C:/Users/User/Downloads/nginx-1.31.10/nginx-1.31.10/ -s reload
```

Викладач так і зробив (22:15): `cd` у папку nginx → `-t` ok → `-s reload`.

---

## 5. Статика через nginx: `STATIC_ROOT` і `collectstatic` (викладач, 22:00–22:18)

### 5.1. Файл стилів застосунку

У `products` створено `static/products/css/style.css`:

```
products/
└── static/
    └── products/          ← ще раз ім'я застосунку — «простір імен» статики
        └── css/
            └── style.css
```

```css
body {
    background-color: #f0f4f8;
    font-family: Arial, sans-serif;
}

h1 {
    color: #2563eb;
    text-align: center;
}
```

Навіщо `static/products/...`, а не просто `static/css/`: після
`collectstatic` усі застосунки зсипаються в **одну** папку. Два
застосунки зі `static/css/style.css` перезапишуть один одного;
`products/css/style.css` і `orders/css/style.css` — ні. Те саме правило,
що з `templates/<app>/`.

### 5.2. `settings.py` (22:00)

```python
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / "staticfiles"
```

| Налаштування | Що означає |
|---|---|
| `STATIC_URL` | **адреса** в браузері: `/static/...` — має збігатися з `location /static/` у nginx |
| `STATIC_ROOT` | **папка на диску**, куди `collectstatic` складе всі файли; саме її роздає nginx (`alias`) |
| (`STATICFILES_DIRS`) | додаткові папки зі статикою поза застосунками (не використовували) |

### 5.3. `collectstatic` (22:02–22:06)

![collectstatic](img/collectstatic.png)

```
python .\manage.py collectstatic
127 static files copied to 'C:\Users\User\PycharmProjects\web_routing_monitoring\staticfiles'.
```

- **127 файлів** — статика **адмінки** (`django.contrib.admin`: CSS, JS,
  іконки). Навіть пустий проєкт має статику.
- Другий запуск після створення `style.css`:
  `1 static file copied ..., 127 unmodified` — копіює лише нове/змінене.
- Результат: `staticfiles/admin/...` і `staticfiles/products/css/style.css`.
- `staticfiles/` — **згенерована** папка: у git не кладуть (у нас уже в
  `.gitignore`), на сервері збирають при кожному деплої.

Навіщо взагалі збирати: у розробці `runserver` сам шукає файли по всіх
`<app>/static/` (застосунок `staticfiles` при `DEBUG=True`). На проді
Django статику **не віддає** — це робить nginx, а nginx дивиться лише в
**одну** папку (`alias`). `collectstatic` зводить усе туди.

Перевірка у нас: тестовий клієнт Django на `/static/products/css/style.css`
дає **404** — сам Django (без `runserver`) статику не роздає. Саме цю
роботу забирає nginx.

### 5.4. Пастка `Test-Path` з відносним шляхом (22:15–22:17)

![Test-Path False](img/test_path_false.png)

```
PS ...\nginx-1.31.10> Test-Path .\staticfiles\products\css\style.css
False
PS ...\web_routing_monitoring> Test-Path .\staticfiles\products\css\style.css
True
```

Той самий файл: `.\` — це **поточна папка**. З папки nginx — `False`, з
папки проєкту — `True`. Звідси правило для конфігу: в `alias` —
**абсолютний** шлях, бо nginx запущено зі своєї папки, а не з проєкту.

### 5.5. Результат (22:18)

![style.css через nginx](img/nginx_static_css.png)

`http://localhost/static/products/css/style.css` — без порту, тобто
через **nginx :80** — показує вміст CSS. У сусідніх вкладках:
`127.0.0.1:8000/products/` (Django напряму) і `Page not found at /` —
`http://localhost/` пройшов через nginx у Django, а кореня в маршрутах
нема (`home` закоментовано, 3.19) → Django 404.

Тобто **обидві гілки схеми з розділу 2 працюють**: `/static/` → диск,
решта → Django.

---

## 6. Sentry на практиці (викладач, 22:23–22:38)

### 6.1. Створення проєкту на sentry.io (22:23–22:27)

![Create a Project](img/sentry_create_project.png)

1. Зареєструватися на **sentry.io** (безкоштовний план), організація
   отримує свій піддомен (`<org>.sentry.io`).
2. **Projects → Create a Project**. Новий Sentry пропонує «Set up Sentry
   using your coding agent» — промпт для ШІ-агента (Claude Code тощо) з
   одноразовим **handoff code** `sntryh_...`: агент сам ставить SDK і шле
   тестову помилку. Внизу — **Set up manually**.
3. Платформа **Django**, ім'я проєкту `web-routing-monitoring` →
   сторінка **Configure Django SDK**.

Сторінка Configure Django SDK (22:27) — модулі: **Error Monitoring**
(увімкнено), Logs, Application Metrics, Tracing, Profiling. Інструкція:

```bash
pip install "sentry-sdk" "django"
```

```python
import sentry_sdk

sentry_sdk.init(
    dsn="https://<ключ>@o<org_id>.ingest.de.sentry.io/<project_id>",
    # To customize collected data (user info, request bodies, AI inputs/outputs),
    # see https://docs.sentry.io/platforms/python/data-management/data-collected/
    # data_collection={"user_info": False},
)
```

- **DSN** (Data Source Name) — адреса, куди SDK шле події: ключ +
  організація + id проєкту. `ingest.de.sentry.io` — дані в ЄС-регіоні.
- DSN не дає читати помилки (лише надсилати), але з ним будь-хто
  засмітить проєкт і з'їсть квоту → **не в git**, а в `.env` / змінну
  середовища. (Скрин із DSN викладача в конспект не кладемо.)

### 6.2. `requirements.txt` (22:28)

![requirements.txt](img/requirements_sentry.png)

```
django>=5.2,<6.0
sentry-sdk
```

- `django>=5.2,<6.0` — будь-яка 5.x від 5.2, але **не** 6.0 (мажорна
  версія може зламати сумісність). Тому в нас окремий venv уроку 31
  (`Урок 31/практика/.venv`) з Django 5.2.19 — як у викладача.
- PyCharm одразу показав плашку `Package requirement 'sentry-sdk' is not
  satisfied` — пакет є в `requirements.txt`, але не в `.venv`.
- Встановлення: `pip install --upgrade sentry-sdk` (або
  `pip install -r requirements.txt`). Встановилась **sentry-sdk 3.0.1**.

### 6.3. `settings.py` — `sentry_sdk.init` (рядок 129)

У викладача `init` — у кінці `settings.py` (рядок 129, після
`DEFAULT_AUTO_FIELD`), DSN — прямо рядком. У нас те саме місце (теж
рядок 129), але DSN — зі змінної середовища:

```python
import os
from pathlib import Path

import sentry_sdk

...

sentry_sdk.init(
    dsn=os.getenv("SENTRY_DSN"),
    # data_collection={"user_info": False},
)
```

Без змінної `SENTRY_DSN` → `dsn=None` → Sentry **вимкнений**, проєкт
працює як звичайно (зручно для розробки й тестів). Увімкнути:

```powershell
$env:SENTRY_DSN = "https://...ingest.de.sentry.io/..."
python .\manage.py runserver
```

### 6.4. Пастка: `TypeError: Unknown option 'send_default_pii'` (22:35)

![send_default_pii](img/sentry_send_default_pii.png)

```
File "...\config\settings.py", line 129, in <module>
    sentry_sdk.init(
...
TypeError: Unknown option 'send_default_pii'
```

Викладач додав `send_default_pii=True` (так пишуть старі інструкції й
статті для sentry-sdk 1.x–2.x, і я сам так написав у розділі 2 — уже
виправлено), а встановилась **3.0.1**, де цю опцію прибрали. Замість неї
— `data_collection={...}` (саме це й показує сторінка Sentry о 22:27).
Перевірили в нашому venv:

```
send_default_pii=False               → TypeError: Unknown option 'send_default_pii'
data_collection={"user_info": False} → OK
```

Висновки:
- помилка в `settings.py` — Django **не стартує взагалі** (лягають усі
  адреси), бо `settings` імпортується першим;
- інструкції з інтернету / ШІ можуть бути під **стару** версію пакета —
  звіряти з офіційною сторінкою (вона генерується під поточну SDK) і з
  `pip show sentry-sdk`;
- `requirements.txt` без версії (`sentry-sdk`) → завтра встановиться 4.0
  і щось знову зламається. На проді фіксують: `sentry-sdk>=3.0,<4.0`.

### 6.5. Тестова помилка: `sentry-test/` (22:35)

`products/urls.py` на 22:35 — заодно виправлено подвійний префікс із 3.19
(`resolve-demo/` замість `products/resolve-demo/`):

```python
    path("routing-demo/", views.routing_demo, name="routing-demo"),
    path("resolve-demo/", views.resolve_demo, name="resolve-demo"),
    path("sentry-test/", views.sentry_test, name="sentry-test"),
```

В'юха — як у розділі Verify інструкції Sentry (сам код викладача на
екран не потрапив):

```python
def sentry_test(request):
    division_by_zero = 1 / 0
    return JsonResponse({"result": division_by_zero})
```

`GET /products/sentry-test/` → **500**, `ZeroDivisionError: division by
zero` — навмисна необроблена помилка, щоб перевірити, що Sentry її
отримує.

### 6.6. Помилка в Sentry (22:38)

![issue у Sentry](img/sentry_issue.png)

**Issues → Feed**, проєкт `web-routing-monitoring`:

| Поле | Значення | Що означає |
|---|---|---|
| Issue | `ZeroDivisionError` / `division by zero` | тип і текст виключення |
| `WEB-ROUTING-MONITORING-1` | короткий id issue | на нього посилаються в задачах / комітах |
| **Unhandled** | червоним | виключення **ніхто не перехопив** → користувач отримав 500 |
| `/products/sentry-test/` | адреса | де впало |
| Last Seen / Age | 34s / 33s | щойно |
| Events / Users | 1 / 1 | скільки разів і скільки різних користувачів |
| Trend 24h / 14d | графік | сплеск = щось зламали деплоєм |

Відкрити issue → stack trace з рядком `division_by_zero = 1 / 0`,
значення змінних, заголовки запиту, breadcrumbs (розділ 2.2).

**Що важливо**: ніхто не писав `try/except` чи `logger.error` — SDK сам
підчепився до Django через `init` у `settings.py` і переслав необроблене
виключення. 404 (`product_detail` з неіснуючим id) у Sentry **не**
потрапить — це нормальна відповідь, не помилка.

### 6.7. Підсумок практики — схема з розділу 2 зібрана

```
browser ──► nginx :80 ─┬─► /static/ → staticfiles\ (collectstatic)    ✔ 22:18
                       └─► /        → runserver :8000 → Django         ✔
                                                         └─► Sentry    ✔ 22:38
```

Чим відрізняється від продакшну: замість `runserver` — gunicorn (Linux)
або waitress (Windows); nginx — як служба; `DEBUG = False`; DSN — у
змінній середовища; HTTPS (`listen 443 ssl`); версії в `requirements.txt`
зафіксовані.

---

## 7. Як усе пов'язано і навіщо — пояснення цілком (розбір 29.11)

### 7.1. Яку проблему вирішували

До цього уроку сайт жив так: `python manage.py runserver` → браузер іде
на `127.0.0.1:8000`. Для розробки досить, але для справжнього сайту —
чотири проблеми:

| Проблема | Чому |
|---|---|
| `runserver` не для продакшну | однопотоковий у суті, без захисту, сам пише `WARNING: This is a development server` |
| Python повільно віддає файли | CSS, JS, картинки — це 90 % запитів сторінки; ганяти їх через Django — марнувати воркери |
| порт `:8000` в адресі | користувач має бачити `example.com`, а не `example.com:8000` |
| ми не знаємо про помилки | користувач бачить 500, закриває вкладку, а розробник дізнається через тиждень (або ніколи) |

Урок закриває всі чотири: **nginx** — вхід, порт 80 і статика;
**gunicorn/runserver** — лише Python-код; **Sentry** — сповіщення про
помилки.

### 7.2. Ролі — хто за що відповідає

Аналогія — ресторан:

| Ресторан | Схема | Що робить |
|---|---|---|
| Двері й адміністратор | **nginx :80** | зустрічає кожного; воду й серветки (статика) дає сам, а замовлення страв передає на кухню |
| Кухня | **Django** (через gunicorn / runserver :8000) | готує страви — те, що треба **обчислити**: JSON з товарами, сторінки |
| Шафа з посудом | **`staticfiles/`** | готове, нічого обчислювати не треба — лише взяти й віддати |
| Інспектор, якому кухар дзвонить, коли щось згоріло | **Sentry** | дізнається про кожну аварію одразу, з деталями |

Порт **80** — «головні двері»: браузер іде на нього за замовчуванням,
тому в адресі порт не пишуть. Порт **8000** — «службовий вхід на
кухню»: туди ходить лише nginx, ззовні його не відкривають.

### 7.3. Шлях запиту — що відбувається насправді

**Запит 1 — `http://localhost/static/products/css/style.css`:**

1. Браузер іде на `localhost:80` → там слухає nginx (`listen 80`).
2. nginx порівнює адресу з `location`: підходять і `/`, і `/static/` —
   бере **довший** збіг, `/static/`.
3. `alias .../staticfiles/` → nginx прибирає `/static/` і шукає файл
   `staticfiles/products/css/style.css` на диску.
4. Знайшов — віддав. **Django навіть не дізнався** про цей запит.

**Запит 2 — `http://localhost/products/2/`:**

1. Браузер → nginx :80.
2. Під `/static/` не підходить → `location /` → `proxy_pass
   http://127.0.0.1:8000` — nginx сам стає «клієнтом» і робить такий
   самий запит до Django, додавши заголовки `Host`, `X-Forwarded-For`
   (щоб Django знав, хто прийшов насправді).
3. Django: `config/urls.py` → префікс `products/` → `include` →
   `products/urls.py` → `<int:product_id>/` → `product_detail(request,
   product_id=2)` → JSON.
4. Відповідь іде назад через nginx до браузера.

**Запит 3 — `http://localhost/products/sentry-test/`:**

1–3. Так само до Django → `sentry_test` → `1 / 0` →
   `ZeroDivisionError`.
4. Ніхто не перехопив → Django віддає **500**.
5. Паралельно SDK Sentry (його підключив `sentry_sdk.init` у
   `settings.py`) бачить необроблене виключення, збирає трейсбек, адресу,
   змінні і **надсилає по HTTPS на сервер Sentry** за адресою з DSN.
6. У панелі Sentry з'являється issue `ZeroDivisionError` — **Unhandled**,
   `/products/sentry-test/`.

### 7.4. Кожен крок викладача — навіщо

| Крок | Навіщо |
|---|---|
| Скачати **Windows-збірку** nginx (а не вихідний код) | вихідний код — для збирання компілятором на Linux; на Windows потрібен готовий `nginx.exe` |
| `nginx.conf`: `listen 80`, `server_name` | сказати nginx, на якому порту і для якого домену працювати |
| `location /` + `proxy_pass :8000` | усе невідоме — на кухню (Django) |
| `proxy_set_header Host / X-Forwarded-For` | без них Django думає, що його відвідує лише nginx з `127.0.0.1` — у логах і Sentry буде неправильний IP, `ALLOWED_HOSTS` може відхилити запит |
| `location /static/` + `alias` | статику — з диска, без Python |
| `.\nginx.exe -t` | перевірити конфіг **до** застосування: помилка в конфігу на проді = сайт не відкривається |
| `.\nginx.exe -s reload` | застосувати новий конфіг **без зупинки** — користувачі не помічають |
| `cd` у папку nginx | nginx на Windows шукає `conf\` і `logs\` від поточної папки |
| `static/products/css/style.css` у застосунку | файл належить застосунку — переносиш застосунок, переноситься і його статика |
| `STATIC_ROOT = BASE_DIR / "staticfiles"` | одна папка, куди зібрати статику **всіх** застосунків + адмінки |
| `collectstatic` | зібрати; nginx дивиться в **одну** папку, а файли розкидані по `<app>/static/` і всередині пакета Django (адмінка) |
| відкрити `localhost/static/...` у браузері | перевірити гілку «статика» — без порту, отже через nginx |
| `localhost/` → `Page not found` | перевірити гілку «Django» — 404 у стилі Django означає, що nginx **передав** запит, а не відповів сам |
| проєкт на sentry.io → DSN | отримати адресу, куди SDK шле помилки |
| `requirements.txt`: `django>=5.2,<6.0`, `sentry-sdk` | записати залежності, щоб інша машина/сервер поставили те саме: `pip install -r requirements.txt` |
| `sentry_sdk.init(dsn=...)` у `settings.py` | `settings` завантажується першим → SDK підключається до Django ще до першого запиту |
| `sentry-test/` з `1 / 0` | навмисно зламати, щоб **переконатися**, що ланцюжок працює, — до того як зламається по-справжньому |

### 7.5. Що з цього важливо запам'ятати

1. **nginx не знає Python.** Він лише розкладає запити: файл з диска
   або передати далі. Уся логіка — у Django.
2. **`location` у nginx і `include` у Django — одна ідея на двох
   рівнях**: префікс адреси → хто обробляє (розділи 3.18–3.20).
3. **Статику на проді роздає nginx, не Django.** Тому `collectstatic` +
   `STATIC_ROOT` + `alias` — три частини одного механізму; без будь-якої
   з них сайт без CSS.
4. **Перед `reload` — `-t`.** Звичка, що рятує прод.
5. **Відносні шляхи залежать від поточної папки** — і в PowerShell
   (`Test-Path .\...`), і в nginx на Windows. У конфігах — абсолютні.
6. **Sentry ловить необроблені помилки сам**, але лише ті, що
   «вилетіли» з в'юхи (500). 404 — не помилка.
7. **DSN — у змінну середовища, не в git.**
8. **Версії пакетів змінюються**: `send_default_pii` працював у
   sentry-sdk 2.x і зламав старт у 3.0. Інструкції звіряти з поточною
   версією, у `requirements.txt` фіксувати межі (`<4.0`).

### 7.6. Як у 1С — уся схема разом

| Урок 31 | 1С |
|---|---|
| nginx :80 | Apache / IIS з веб-публікацією (`default.vrd`) |
| `location /` → `proxy_pass :8000` | публікація: `/база/hs/...` → модуль `wsap24.dll` → сервер 1С |
| `location /static/` → диск | файли поруч із публікацією, які Apache віддає сам (картинки, `.html`) |
| `.\nginx.exe -t` / `-s reload` | `httpd -t` / перезапуск служби Apache після правки `httpd.conf` |
| Django + `urls.py` | HTTP-сервіс: шаблони URL → обробники |
| `collectstatic` | вивантажити макети/картинки з конфігурації в папку для веб-сервера |
| Sentry | «Сервис регистрации ошибок»: звіт про помилку автоматично йде на сервер |
| DSN | адреса сервісу реєстрації помилок у налаштуваннях |
| `requirements.txt` | версія платформи, під яку зібрана конфігурація |
