# Урок 33 — Деплой: продакшн-налаштування

Конспект заняття 4 грудня 2026.

| Розділ | Тема |
|---|---|
| 0 | повторення уроку 32, що таке workflow |
| 1 | продакшн-середовище, `DEBUG`, редирект, логування, «три ноги» |
| 2 | `settings.py` перед деплоєм, `ALLOWED_HOSTS` |
| 3 | схема продакшну: nginx, gunicorn, rqworker, PostgreSQL, Redis |
| 4 | DNS |
| 5–7 | gunicorn: master і воркери, `wsgi.py`, параметри запуску |
| 8 | event loop, багатозадачність, корутина, `yield from` |
| 9 | змінні середовища та `.env` |
| 10 | хмара, AWS |
| 11 | віртуалізація, контейнеризація, гіпервізор |
| 12 | 9 кроків деплою (схема викладача) |
| 13 | підсумок уроку |
| 14 | розбір ДЗ 33.1: settings, CI/CD, Docker Hub, Railway + Neon + Upstash |

---

## 0. Повторення уроку 32 — CI/CD: автоматизація розробки

### 0.1. Що було

```
CI                   на кожен push: checkout → Python → залежності → лінтер → тести → образ
CD                   викладка перевіреного артефакту на сервер
Delivery/Deployment  чи є ручне підтвердження перед продом (Deployment = Delivery мінус кнопка)
workflow → job → step   ієрархія GitHub Actions; .github/workflows/*.yml
on: push / pull_request / workflow_dispatch   тригери; останній — кнопка «Run workflow»
needs:               порядок job'ів; без needs — паралельно
pytest-cov           --cov=... --cov-fail-under=80 — скільки коду пройшли тести
ruff check / --fix / format / format --check   лінтер і форматер, налаштування в pyproject.toml
pip-audit            вразливості в залежностях
Jenkinsfile          pipeline { stages { stage { steps { bat '...' } } } post { failure {} } }
```

### 0.2. Ключові правила

| Тема | Правило |
|---|---|
| CI | ваші ручні кроки, записані у файл і виконані на **чистій** машині |
| Залежності | чого нема в git і `requirements.txt`, того нема і в CI |
| Зелений ≠ правильний | читати анотації й логи: `python_version`, дві `test_divide`, 100 % coverage при червоному тесті |
| Ключі YAML/TOML | дефіс: `python-version`, `indent-style` |
| `push` → `rejected (fetch first)` | спершу `git pull` |
| `.gitignore` | до першого `git add`: `.venv/`, `.idea/`, `__pycache__/`, `.env` |
| Секрети | у Secrets репозиторію / змінні середовища, не у файлах |

### 0.3. Питання для самоперевірки

1. Чим Continuous Delivery відрізняється від Continuous Deployment?
   Як це записати в GitHub Actions?
2. Workflow зелений, а в анотаціях `Unexpected input(s) 'python_version'`.
   На якій версії Python пройшли тести?
3. Покриття 100 %, а тест упав. Що тоді показує coverage?
4. Локально `pytest --cov` працює, а в CI — `unrecognized arguments: --cov`. Чому?
5. `ruff check . --fix` проти `ruff format .` — у чому різниця?
6. Три job'и без `needs:` — у якому порядку виконуються?
7. CI зелений, образ зібраний, викладений на сервер — і сайт віддає
   жовту сторінку Django з усім стеком і налаштуваннями. Що забули?
   (Відповідь: `DEBUG = True` на проді — ось тема уроку.)

### 0.4. Місток до уроку 33 — «код той самий, налаштування — інші»

Конвеєр довозить код до сервера. Але `settings.py`, з яким ми
працювали весь курс, — **для розробки**: `DEBUG = True`,
`SECRET_KEY` прямо в коді, `ALLOWED_HOSTS = []`, SQLite, статику
роздає `runserver`. На проді все це або небезпечно, або не працює.

```
                 розробка (runserver)          продакшн (gunicorn + nginx)
DEBUG            True — жовта сторінка          False — коротке «Server Error (500)»
SECRET_KEY       рядок у settings.py            змінна середовища, не в git
ALLOWED_HOSTS    [] (пускає localhost)          ['example.com'] — інакше 400 Bad Request
БД               SQLite-файл                    PostgreSQL, пароль — зі змінної середовища
статика          runserver сам                  collectstatic → STATIC_ROOT → nginx
HTTPS/cookies    http, звичайні cookies          SECURE_SSL_REDIRECT, *_COOKIE_SECURE, HSTS
логи             print у консоль                 LOGGING у файл / stdout контейнера, Sentry
перевірка        —                               python manage.py check --deploy
```

Ідея уроку: **один код — різні налаштування** для різних середовищ
(dev / test / prod), а все, що відрізняється або секретне, — зі
змінних середовища (`.env`, `django-environ` / `python-decouple`,
`os.environ`).

### 0.5. Як у 1С

| Django | 1С |
|---|---|
| `settings.py` для dev і prod | одна конфігурація, але різні **параметри інформаційної бази** (тестова / робоча) |
| `DEBUG = True` | режим налагодження (`/debug`) — на робочому сервері вимкнений |
| жовта сторінка з трасою | вікно помилки з «Подробнее» і стеком — користувачу її показувати не варто |
| `SECRET_KEY`, пароль БД у змінних середовища | пароль до SQL-сервера — в налаштуваннях кластера, а не в модулі |
| `ALLOWED_HOSTS` | публікація на веб-сервері лише під потрібним ім'ям (`.vrd`, віртуальний каталог) |
| `check --deploy` | «Проверка конфигурации» з прапорцями перед оновленням робочої бази |
| `LOGGING` | журнал реєстрації |

### 0.6. Що таке workflow (питання на занятті)

**Workflow** — файл-сценарій конвеєра в репозиторії
(`.github/workflows/*.yml`): **коли** запускати (`on:`) і **що**
робити (`jobs:` → `steps:`).

```
workflow (файл .yml)  →  job (окрема машина)  →  step (одна команда)
```

Як у 1С: регламентне завдання + скрипт оновлення бази.

---

## 1. Продакшн-середовище

**Продакшн (prod)** — сервер, з яким працюють **реальні користувачі** і
реальні дані. Помилка тут = простій і втрата грошей/даних.

Середовища:

```
dev (розробка)  →  test / staging (перевірка, копія проду)  →  prod (бойове)
```

Чим prod відрізняється від dev — лише **налаштуваннями**, код той самий:

| | dev | prod |
|---|---|---|
| `DEBUG` | `True` | `False` |
| `SECRET_KEY`, паролі | у коді | у змінних середовища (`.env`), не в git |
| `ALLOWED_HOSTS` | `[]` | `['mysite.com']` |
| БД | SQLite | PostgreSQL |
| сервер | `runserver` | gunicorn + nginx |
| статика | `runserver` | `collectstatic` → nginx |
| HTTPS | ні | так |

Перевірка перед викладкою: `python manage.py check --deploy`.

Як у 1С: dev — база розробника, staging — тестова база з копією даних,
prod — робоча база.

### 1.1. Чому на проді `DEBUG = False` (питання на занятті)

`DEBUG = True` — режим для розробника. На проді він небезпечний:

| Що робить `DEBUG = True` | Чим це погано на проді |
|---|---|
| при помилці — сторінка з трасою, кодом і локальними змінними | чужий бачить, як влаштований сайт, шляхи, SQL, дані користувачів |
| на 404 показує список усіх маршрутів | готова карта сайту для зламу, включно з адмінкою |
| запам'ятовує всі SQL-запити (`connection.queries`) | пам'ять процесу росте |

Налаштування з `SECRET`, `PASS`, `KEY`, `TOKEN` у назві Django на цій
сторінці закриває зірочками, але локальні змінні й дані запиту все
одно можуть видати зайве.

**Що зміниться після `DEBUG = False`:**

1. Треба заповнити `ALLOWED_HOSTS`: інакше `runserver` не запуститься,
   а під gunicorn усі запити отримають `400` (розділ 2).
2. `runserver` перестає роздавати статику: `collectstatic` + nginx.
3. Замість траси — коротка сторінка; свої — шаблони `404.html`, `500.html`.
4. Помилки дивимося в логах (`LOGGING`) або в Sentry.

```python
import os

DEBUG = os.environ.get("DEBUG", "False") == "True"
```

**Важливо:** не `bool(os.environ.get("DEBUG"))`: змінна середовища це
рядок, а `bool("False")` дорівнює `True`. За замовчуванням — вимкнено:
забули задати змінну, і прод усе одно закритий.

Як у 1С: користувачу не показують налагоджувач і стек викликів,
подробиці помилки йдуть у журнал реєстрації.

### 1.2. Редирект (HTTP → HTTPS)

**Редирект** — відповідь сервера «тут не обслуговую, іди за іншою
адресою»: код 3xx + заголовок `Location`. Браузер переходить сам.

| Код | Значення |
|---|---|
| `301` | переїхали назавжди (браузер запам'ятовує) |
| `302` | тимчасово |

На проді головний редирект — з `http://` на `https://`:

```python
# settings.py
SECURE_SSL_REDIRECT = True
# nginx приймає HTTPS, а до Django йде по HTTP —
# про справжній протокол Django дізнається із заголовка
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

```nginx
server {
    listen 80;
    server_name mysite.com;
    return 301 https://$host$request_uri;
}

# у server з listen 443 ssl, всередині location /
proxy_set_header X-Forwarded-Proto $scheme;
```

**Важливо:**

- без `SECURE_PROXY_SSL_HEADER` за nginx вийде **нескінченний
  редирект** (`ERR_TOO_MANY_REDIRECTS`): Django вважає кожен запит
  HTTP і знову відправляє на HTTPS;
- цьому заголовку можна довіряти, лише коли його ставить сам nginx;
- на локальному `runserver` не вмикати: HTTPS він не вміє, а `301`
  браузер запам'ятає.

У в'юхах — той самий механізм, але за логікою застосунку:
`return redirect("product_list")` (за замовчуванням `302`).

Як у 1С: налаштування веб-сервера, яке переводить публікацію бази з
`http` на `https`.

### 1.3. Логування

**Лог** — щоденник програми: що сталося, коли і наскільки це серйозно.
На проді `DEBUG = False`, траси на екрані немає, тож причину помилки
видно тільки в логах.

Рівні (від дрібного до аварії):

```
DEBUG → INFO → WARNING → ERROR → CRITICAL
```

Поріг `INFO` означає: писати `INFO` і все важливіше, `DEBUG` відкинути.

Чотири деталі: **logger** (хто пише) → **handler** (куди: консоль,
файл, пошта) → **formatter** (у якому вигляді); **level** — поріг.

```python
# settings.py
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{asctime} {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": BASE_DIR / "logs" / "app.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "encoding": "utf-8",
            "formatter": "verbose",
        },
    },
    "root": {"handlers": ["console", "file"], "level": "INFO"},
}
```

```python
# views.py
import logging

logger = logging.getLogger(__name__)


def pay(request, order_id):
    logger.info("Оплата замовлення %s", order_id)
    try:
        charge(order_id)
    except PaymentError:
        logger.exception("Оплата не пройшла: %s", order_id)
        raise
```

**Важливо:**

- без свого `LOGGING` при `DEBUG = False` Django не виводить траси в
  консоль — лише шле листи на `ADMINS` (якщо налаштовані пошта й
  адреси);
- папка `logs/` має існувати, інакше проєкт не стартує
  (`Unable to configure handler 'file'`);
- `logger.exception()` — лише всередині `except`: сам додає трасу;
- паролі, токени, номери карток у лог **не писати**;
- у Docker зазвичай пишуть тільки в консоль (`docker logs`); ротація
  файлу з кількома воркерами gunicorn працює ненадійно;
- `RotatingFileHandler` — файл виріс до `maxBytes`, починається новий,
  зберігається `backupCount` старих.

Як у 1С: журнал реєстрації, рівні — «Информация», «Предупреждение»,
«Ошибка»; `logger.exception` — як `ЗаписьЖурналаРегистрации` з
`ПодробноеПредставлениеОшибки(ИнформацияОбОшибке())`.

### 1.4. «Три ноги» спостереження за продом

Зрозуміли як **три опори спостережуваності** (observability): як
табурет на трьох ногах — без однієї падає.

| Нога | Питання | Приклад | Інструменти | Як у 1С |
|---|---|---|---|---|
| **Логи** | **що** сталося? | `ERROR Оплата не пройшла: 15` | `logging`, `docker logs`, Sentry | журнал реєстрації |
| **Метрики** | **скільки** і чи росте? | запити/с, час відповіді, % помилок, CPU, пам'ять | Prometheus + Grafana | лічильники продуктивності, ЦКП |
| **Трейси** | **де** запит витратив час? | nginx 2 мс → Django 40 мс → SQL 900 мс | OpenTelemetry, Jaeger, Sentry Performance | замір продуктивності, технологічний журнал |

Порядок пошуку проблеми:

```
метрики: «помилок стало більше о 14:00»
  → трейси: «гальмує запит /orders/, а в ньому SQL»
    → логи: «ось сам виняток і номер замовлення»
```

**Важливо:** метрики дешеві й показують картину в цілому, але не
пояснюють причину; логи пояснюють, але в них легко потонути.

---

## 2. `settings.py` перед деплоєм (проєкт викладача, 19:56)

Викладач відкрив `django_redis_cache_demo` (Django 5.2) і показує
блок «Quick-start development settings — unsuitable for production»:

```python
# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-...'  # у конспект ключ не переписуємо

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = []
```

Три рядки, які **обов'язково** міняють для проду: `SECRET_KEY` (зі
змінної середовища), `DEBUG = False`, `ALLOWED_HOSTS`.

### 2.1. `ALLOWED_HOSTS`

Список доменів та IP, під якими Django **погоджується відповідати**.
Він порівнює з ним заголовок `Host` запиту; чужий → `400 Bad Request`
(`DisallowedHost`). Захищає від підміни `Host` (наприклад, щоб у листі
скидання пароля не з'явилося посилання на чужий сайт).

| Значення | Що пускає |
|---|---|
| `[]` при `DEBUG = True` | лише `localhost`, `*.localhost`, `127.0.0.1`, `[::1]` |
| `['mysite.com']` | тільки цей домен |
| `['.mysite.com']` | домен і всі піддомени |
| `['192.168.1.10']` | звернення за IP |
| `['*']` | будь-кого — на проді не можна |

```python
import os

ALLOWED_HOSTS = os.environ.get(
    "ALLOWED_HOSTS", "localhost,127.0.0.1"
).split(",")
```

**Важливо:**

- пишуть **без** `https://` і без порту: `mysite.com`;
- а в `CSRF_TRUSTED_ORIGINS` — навпаки, зі схемою: `https://mysite.com`;
- за nginx потрібен `proxy_set_header Host $host;`, інакше Django
  побачить внутрішню адресу замість домену.

Як у 1С: під яким ім'ям опублікована база на веб-сервері — за чужим
ім'ям вона не відкриється.

---

## 3. Схема продакшну (схема викладача, Paint, 20:01)

```
                     nginx
          ┌────────────┼────────────┐
          ▼            ▼            ▼
       FileSys      gunicorn     rqworker
     (static,          │            │
      media)           ▼            ▼
                  ┌──────── Django app ────────┐
                  └──────┬───────────┬─────────┘
                         ▼           ▼
                    PostgreSQL     Redis
```

| Блок | Що робить | Як у 1С |
|---|---|---|
| **nginx** | приймає всі запити з інтернету, HTTPS, вирішує «куди далі» | веб-сервер (IIS / Apache) перед кластером |
| **FileSys** | файли з диска: `static/` (CSS, JS) і `media/` (завантажене користувачами) — nginx віддає сам, без Python | картинки й скрипти веб-клієнта |
| **gunicorn** | WSGI-сервер: тримає кілька процесів-воркерів із Django | робочі процеси (`rphost`) |
| **rqworker** | окремий процес для **фонових** задач (листи, звіти, імпорт) | фонові та регламентні завдання |
| **Django app** | один і той самий код для gunicorn і для rqworker | конфігурація |
| **PostgreSQL** | основні дані | SQL-сервер |
| **Redis** | кеш (урок 29) і черга задач | сеансові дані + черга фонових завдань |

Шлях запиту:

```
GET /static/style.css → nginx → диск                      (Django не бере участі)
GET /orders/          → nginx → gunicorn → Django → PostgreSQL / Redis
«надіслати лист»      → Django кладе задачу в Redis → rqworker забирає і виконує
```

**Важливо:**

- стрілку `nginx → rqworker` не треба розуміти буквально: воркер RQ не
  приймає HTTP-запитів, nginx з ним не спілкується. Задачу кладе
  Django в Redis, а воркер **сам** забирає її звідти;
- RQ (Redis Queue) — простіша альтернатива Celery (урок 30); з
  `django-rq` воркер запускають `python manage.py rqworker`;
- gunicorn і стандартний воркер RQ на Windows не працюють — їх
  запускають на Linux або в Docker.

---

## 4. DNS

**DNS (Domain Name System)** — «телефонна книга» інтернету: за доменом
`mysite.com` віддає IP-адресу сервера. Комп'ютери з'єднуються за IP,
люди пам'ятають імена.

```
браузер: mysite.com?  → DNS-сервер: 203.0.113.10
браузер → 203.0.113.10:443  → nginx → gunicorn → Django
```

| Запис | Що містить | Приклад |
|---|---|---|
| `A` | ім'я → IPv4 | `mysite.com → 203.0.113.10` |
| `AAAA` | ім'я → IPv6 | `mysite.com → 2001:db8::10` |
| `CNAME` | ім'я → інше ім'я (псевдонім) | `www.mysite.com → mysite.com` |
| `MX` | куди доставляти пошту | `mysite.com → mail.mysite.com` |
| `TXT` | довільний текст: підтвердження домену, SPF | `v=spf1 ...` |

**TTL** — скільки секунд відповідь можна тримати в кеші.

Щоб викласти сайт: купити домен → створити `A`-запис на IP сервера →
додати домен в `ALLOWED_HOSTS` і `server_name` nginx → випустити
HTTPS-сертифікат (Let's Encrypt).

Перевірка:

```powershell
nslookup mysite.com
ipconfig /flushdns    # очистити локальний кеш DNS
```

**Важливо:**

- зміни в DNS видно **не одразу**: старі відповіді живуть у кешах до
  кінця TTL; перед переїздом на інший сервер TTL зменшують заздалегідь;
- DNS знає лише адресу, **порту** він не задає;
- файл `C:\Windows\System32\drivers\etc\hosts` — локальна «книжка» з
  пріоритетом над DNS: зручно перевірити сайт до зміни записів;
- у Docker Compose є свій DNS: контейнери звертаються один до одного
  за **іменем сервісу** (`db`, `redis`, `web`), а не за IP.

Як у 1С: у рядку підключення пишуть ім'я сервера (`srv-1c`), а не IP;
сервер переїхав — міняють запис у DNS, а не список баз у всіх
користувачів.

---

## 5. Gunicorn: master і воркери (схема викладача, Paint, 20:10)

```
        gunicorn config.wsgi:application
                      │
                      ▼
               master process (mp)
          ┌───────────┼───────────┐
          ▼           ▼           ▼
       worker 1    worker 2    worker 3
          │           │           │
          ▼           ▼           ▼
      request 1   request 2   request 3
          └───────────┼───────────┘
                      ▼
                  Django app
```

`config.wsgi:application` = «модуль `config/wsgi.py`, у ньому змінна
`application`».

| Хто | Що робить |
|---|---|
| **master** | запускає воркерів, стежить за ними, впалий або завислий замінює новим; запитів сам не обробляє |
| **worker** | окремий процес з власною копією Django; звичайний (`sync`) — **один запит за раз** |

3 воркери = 3 запити одночасно, четвертий чекає в черзі.

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
```

Ті самі налаштування файлом (`gunicorn.conf.py` у поточній папці
підхоплюється сам):

```python
bind = "0.0.0.0:8000"
workers = 3
timeout = 30
accesslog = "-"
```

Скільки воркерів: орієнтир `2 × кількість ядер + 1` (2 ядра → 5), далі
дивитися на пам'ять і метрики. За замовчуванням воркер **один**.

**Важливо:**

- на схемі стрілки від master «роздає запити» — спрощення: вільний
  воркер **сам** бере з'єднання зі спільного сокета;
- у кожного воркера **своя пам'ять**: глобальні змінні й `LocMemCache`
  не спільні — тому кеш і сесії тримають у Redis або БД;
- запит довший за `timeout` (30 с) → `WORKER TIMEOUT`, воркер убито;
  довгі задачі віддають rqworker / Celery;
- якщо запити в основному чекають (БД, зовнішні API), допомагають
  потоки: `--threads 4`.

Як у 1С: master — агент і менеджер кластера (`ragent`, `rmngr`),
воркери — робочі процеси `rphost`; впав `rphost` — кластер піднімає
новий.

---

## 6. `wsgi.py` і `DJANGO_SETTINGS_MODULE` (викладач, 20:12)

`django_redis_cache_demo/wsgi.py`:

```python
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_redis_cache_demo.settings')

application = get_wsgi_application()
```

| Рядок | Що означає |
|---|---|
| `DJANGO_SETTINGS_MODULE` | змінна середовища: **який файл налаштувань** брати |
| `setdefault(...)` | поставити значення, **лише якщо** змінна ще не задана |
| `get_wsgi_application()` | завантажує Django і повертає WSGI-застосунок |
| `application` | саме цю змінну шукає gunicorn |

Запуск цього проєкту:

```bash
gunicorn django_redis_cache_demo.wsgi:application
```

### 6.1. Різні налаштування для dev і prod

Завдяки `setdefault` файл налаштувань можна підмінити ззовні, не
чіпаючи код (поділ на файли — доповнення, викладач його ще не
показував):

```
django_redis_cache_demo/settings/
    __init__.py
    base.py     спільне
    dev.py      from .base import *   +  DEBUG = True
    prod.py     from .base import *   +  DEBUG = False, ALLOWED_HOSTS, HTTPS
```

```bash
# Linux
export DJANGO_SETTINGS_MODULE=django_redis_cache_demo.settings.prod
gunicorn django_redis_cache_demo.wsgi:application
```

```powershell
# Windows, перевірка прод-налаштувань
python manage.py check --deploy --settings=django_redis_cache_demo.settings.prod
```

**Важливо:**

- той самий `setdefault` є в `manage.py`, `asgi.py` (і в `celery.py`,
  якщо є) — змінна середовища перебиває всі;
- якщо `settings.py` став папкою `settings/`, файли лежать на рівень
  глибше: `BASE_DIR = Path(__file__).resolve().parent.parent.parent`;
- рядок 14 довший за 79 символів — його генерує сам Django.

Як у 1С: параметр запуску, який каже, до якої бази підключатися
(`/IBName`), — конфігурація та сама, оточення різне.

---

## 7. Параметри запуску gunicorn (викладач, Paint, 20:18)

Як на схемі:

```bash
gunicorn config.wsgi:app \
    --workers 4 \
    --bind 0.0.0.0:8000 \
    --timeout 60
```

| Частина | Що означає |
|---|---|
| `config.wsgi:app` | `модуль:змінна` — що саме запускати (`app` на схемі обведено) |
| `--workers 4` | 4 процеси-воркери (за замовчуванням 1) |
| `--bind 0.0.0.0:8000` | слухати порт 8000 на всіх мережевих інтерфейсах |
| `--timeout 60` | воркер, який мовчить понад 60 с, вбивається і замінюється (за замовчуванням 30) |
| `\` | перенесення довгої команди на наступний рядок |

**Важливо:**

- у Django-проєкті змінна у `wsgi.py` називається **`application`**
  (розділ 6), тому треба `config.wsgi:application`. З `:app` gunicorn
  не стартує: `Failed to find attribute 'app' in 'config.wsgi'`. `app`
  — звичне ім'я у Flask і FastAPI;
- `config` — назва папки з `wsgi.py`; у проєкті з уроку це
  `django_redis_cache_demo.wsgi:application`;
- після `\` не повинно бути нічого, навіть пробілу; у PowerShell
  замість `\` — зворотний апостроф `` ` ``;
- `0.0.0.0` відкриває порт для всієї мережі. Якщо nginx на тому ж
  сервері без Docker — безпечніше `127.0.0.1:8000`; у контейнері
  потрібен саме `0.0.0.0`;
- nginx теж має свій ліміт: `proxy_read_timeout` (за замовчуванням
  60 с). Збільшуєте `--timeout` — дивіться і на нього, інакше буде
  `504 Gateway Timeout`.

Як у 1С: параметри кластера — кількість робочих процесів, порт і
обмеження часу виконання серверного виклику.

---

## 8. Event loop (цикл подій)

**Event loop** — диспетчер **одного** потоку: виконує задачу, доки та
не дійде до `await` (чекає мережу, БД), тоді бере наступну; коли
відповідь прийшла — повертається. Основа `asyncio` та ASGI (урок 23).

```python
import asyncio


async def handle(name):
    print(f"{name}: початок")
    await asyncio.sleep(1)  # поки чекаємо — loop робить інше
    print(f"{name}: кінець")


async def main():
    await asyncio.gather(handle("A"), handle("B"))


asyncio.run(main())  # близько 1 с, а не 2
```

| | sync-воркер (WSGI) | async-воркер (ASGI) |
|---|---|---|
| запитів одночасно в одному процесі | 1 | багато, поки вони **чекають** |
| сервер | `gunicorn config.wsgi:application` | `uvicorn config.asgi:application --workers 4` |
| коли підходить | звичайний Django, обчислення | багато очікування: зовнішні API, WebSocket |

**Важливо:**

- `time.sleep()` або `requests.get()` всередині `async def` **зупиняють
  увесь loop**: усі інші запити стоять. Треба `await asyncio.sleep()`,
  асинхронний клієнт (`httpx.AsyncClient`);
- синхронний ORM в async-коді → `SynchronousOnlyOperation`; брати
  `aget()`, `acreate()` або `sync_to_async`;
- на важких обчисленнях async не прискорює: тут потрібні процеси
  (воркери) або черга задач.

Як у 1С: офіціант, який не стоїть біля кухні в очікуванні страви, а
обслуговує інші столики. У 1С найближче — асинхронні методи клієнта
(`Асинх` / `Ждать`): форма не «зависає», поки чекає відповіді.

### 8.1. Витісняюча і кооперативна багатозадачність

Питання: **хто вирішує, коли перемкнутися** на іншу задачу.

| | витісняюча (preemptive) | кооперативна (cooperative) |
|---|---|---|
| хто перемикає | **ОС / інтерпретатор** — забирає процесор у будь-яку мить | **сама задача** — віддає керування на `await` |
| приклади | процеси, потоки (`threading`, `--threads`) | `asyncio` (event loop), грінлети / gevent (урок 24) |
| одна задача «зависла» в обчисленнях | інші все одно отримають свою чергу | **стоять усі** |
| гонки даних | можливі майже будь-де → `Lock` | перемикання лише на `await`, гонок менше |
| ціна | потоки й процеси «дорогі» по пам'яті | тисячі задач — дешево |

```python
import threading

counter = 0
lock = threading.Lock()


def increment():
    global counter
    with lock:  # без lock потік можуть перервати посеред +=
        counter += 1
```

**Важливо:**

- GIL у CPython не рятує від гонок: `counter += 1` — це кілька кроків,
  і між ними можливе перемикання (інтерпретатор пропонує його приблизно
  кожні 5 мс);
- в async гонка теж можлива, якщо між «прочитав» і «записав» стоїть
  `await`;
- воркери gunicorn — окремі процеси, їх витісняє ОС: один завислий не
  зупиняє інших.

Як у 1С: фонові завдання й сеанси планує платформа та ОС
(витісняюче); а `Асинх` / `Ждать` на клієнті — кооперативно: поки код
не дійшов до `Ждать`, форма зайнята ним.

### 8.2. Корутина

**Корутина** — функція, яка вміє **зупинитися посередині** (на
`await`), віддати керування і потім продовжити з того ж місця.
Оголошується `async def`.

```python
import asyncio


async def make_tea(name):
    await asyncio.sleep(1)
    return f"чай для {name}"


async def main():
    coroutine = make_tea("Анни")  # ще НІЧОГО не виконується
    print(coroutine)              # <coroutine object make_tea at ...>
    print(await coroutine)        # ось тепер виконується

    # по черзі — близько 2 с
    await make_tea("Бориса")
    await make_tea("Віри")

    # разом — близько 1 с
    await asyncio.gather(make_tea("Бориса"), make_tea("Віри"))


asyncio.run(main())
```

| Звичайна функція | Корутина |
|---|---|
| `def` | `async def` |
| виклик одразу виконує | виклик лише **створює об'єкт** |
| іде від початку до `return` без пауз | робить паузи на `await` |
| запуск — просто `f()` | `await f()`, `asyncio.run(f())`, `asyncio.create_task(f())` |

**Важливо:**

- забутий `await` — не помилка в момент виклику: код просто не
  виконається, буде `RuntimeWarning: coroutine ... was never awaited`;
- `await` можна писати лише всередині `async def`;
- два `await` поспіль **не** паралельні — разом їх запускають
  `gather` або `create_task`;
- схоже на генератор з `yield`: теж пауза і продовження з того ж
  місця.

Як у 1С: асинхронна процедура `Асинх Процедура …` з `Ждать`
усередині.

### 8.3. `yield from`

`yield` — генератор віддає **одне** значення і стає на паузу.
`yield from` — **передає роботу іншому генератору**: віддає всі його
значення, а потім отримує те, що той повернув через `return`.

```python
def inner():
    yield 1
    yield 2
    return "готово"


def outer():
    result = yield from inner()
    yield result


print(list(outer()))  # [1, 2, 'готово']
```

Спрощено це `for item in inner(): yield item`, але `yield from` ще й
забирає значення `return` та пропускає всередину `send()` і `throw()`.

Зв'язок з корутинами:

```
Python 3.3     з'явився yield from
Python 3.4     asyncio: @asyncio.coroutine + yield from
Python 3.5     async def + await — те саме, але окремим синтаксисом
Python 3.11    @asyncio.coroutine прибрали
```

**Важливо:**

- `yield inner()` (без `from`) віддасть **сам об'єкт генератора**, а не
  його значення;
- `list(outer())` не показує `return` самого `outer` — лише те, що
  віддано через `yield`;
- всередині `async def` писати `yield from` не можна (`SyntaxError`) —
  там `await`.

Як у 1С: прямого аналога немає; найближче — процедура викликає іншу,
і та по одному віддає рядки вибірки, поки не закінчаться.

---

## 9. Змінні середовища

**Змінна середовища** — пара «ім'я = значення», яку програма отримує
**ззовні**, від ОС / Docker / сервера. Код той самий, значення на
кожному сервері свої; секрети не потрапляють у git.

Задати:

```powershell
# PowerShell — лише в цьому вікні
$env:DEBUG = "True"
python manage.py runserver
```

```bash
# Linux
export DEBUG=True
```

Прочитати в Python:

```python
import os

SECRET_KEY = os.environ["SECRET_KEY"]       # нема → KeyError
DEBUG = os.environ.get("DEBUG", "False") == "True"
CONN_MAX_AGE = int(os.environ.get("CONN_MAX_AGE", "60"))
```

### 9.1. Файл `.env`

Щоб не набирати щоразу (`pip install python-dotenv`):

```ini
# .env — НЕ комітити
SECRET_KEY='замініть-на-свій'
DEBUG=False
ALLOWED_HOSTS=mysite.com,www.mysite.com
```

```python
# settings.py
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ["SECRET_KEY"]
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost").split(",")
```

- `.env` — у `.gitignore`;
- `.env.example` — той самий список імен **без значень**, його
  комітять;
- у Docker Compose: `env_file: .env`;
- новий секретний ключ:
  `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`.

**Важливо:**

- значення **завжди рядок**: числа — `int()`, прапорці — порівняння з
  `"True"`;
- обов'язкові секрети читайте через `os.environ["..."]`: краще впасти
  на старті, ніж працювати з порожнім ключем;
- `load_dotenv` **не перезаписує** вже задані змінні — реальне
  середовище сервера головніше за файл;
- `$env:` у PowerShell зникає разом із вікном;
- ключ, що вже побував у git, вважати викраденим — згенерувати новий.

Як у 1С: параметри, які не зашивають у модуль, — рядок підключення
інформаційної бази, константи з адресами й ключами сервісів: на
тестовій і робочій базі вони різні.

---

## 10. Cloud (хмара)

**Хмара** — чужі сервери й готові сервіси, які **орендують через
інтернет** і платять за використане. Не треба купувати залізо; сервер
створюється за хвилини.

| Модель | Що дають | Ви керуєте | Приклади |
|---|---|---|---|
| **IaaS** | порожню віртуальну машину | ОС, nginx, gunicorn, БД, код | AWS EC2, DigitalOcean, Hetzner |
| **PaaS** | платформу: «дайте код з git» | кодом і налаштуваннями | Render, Railway, Heroku, PythonAnywhere |
| **SaaS** | готову програму | лише даними | Gmail, GitHub |

Наша схема (розділ 3) у хмарі:

| У нас | Готовий сервіс (на прикладі AWS) |
|---|---|
| gunicorn + nginx на сервері | EC2 або контейнери (ECS) |
| PostgreSQL | RDS — керована база з бекапами |
| Redis | ElastiCache |
| `static/`, `media/` | S3 — файлове сховище |
| змінні середовища, секрети | налаштування сервісу / Secrets Manager |

**Важливо:**

- на PaaS і в контейнерах диск часто **тимчасовий**: після
  перезапуску `media/` і SQLite зникають → S3 і PostgreSQL;
- платиться за час і трафік: забутий увімкнений ресурс продовжує
  коштувати грошей;
- хмара відповідає за залізо, а за паролі, відкриті порти і
  `DEBUG = False` — ви.

Як у 1С: власний сервер у серверній — «не хмара»; орендована
віртуалка під 1С — IaaS; **1С:Fresh** (BAF у хмарі) — SaaS.

### 10.1. AWS

**AWS (Amazon Web Services)** — найбільша хмара, від Amazon. Понад
200 сервісів; для деплою Django вистачає кількох:

| Сервіс | Що це | У нашій схемі |
|---|---|---|
| **EC2** | віртуальний сервер | де живуть nginx і gunicorn |
| **S3** | сховище файлів (bucket) | `media/`, `static/`, бекапи |
| **RDS** | керована база | PostgreSQL |
| **ElastiCache** | керований кеш | Redis |
| **Route 53** | DNS | `A`-запис домену (розділ 4) |
| **ACM** | сертифікати | HTTPS |
| **CloudWatch** | логи, метрики, алерти | «три ноги» (розділ 1.4) |
| **IAM** | користувачі й права | хто і що може робити |
| **Elastic Beanstalk** | PaaS поверх EC2 | «ось код — розгорни» |

**Регіон** — географічне місце дата-центрів (`eu-central-1` —
Франкфурт); його вибирають ближче до користувачів.

`media/` в S3 (`pip install django-storages[s3]`):

```python
# settings.py
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {"bucket_name": os.environ["AWS_BUCKET"]},
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
```

**Важливо:**

- ключі доступу AWS **ніколи** в git: боти знаходять їх за лічені
  хвилини і запускають сервери за ваш рахунок;
- не працювати під root-акаунтом: окремий користувач IAM з мінімальними
  правами + двофакторний вхід;
- одразу налаштувати сповіщення про витрати (AWS Budgets);
- пробний безкоштовний рівень має ліміти й термін — перевіряти умови;
- не відкривати в інтернет порт бази (5432) і bucket без потреби.

Як у 1С: IAM — це ролі та права користувачів, тільки не на довідники,
а на сервери, бази й файли.

---

## 11. Віртуалізація і контейнеризація

Обидві дають **ізольовані середовища** на одному сервері, але на
різних рівнях.

```
ВІРТУАЛІЗАЦІЯ                      КОНТЕЙНЕРИЗАЦІЯ

[app]    [app]    [app]            [app]    [app]    [app]
[libs]   [libs]   [libs]           [libs]   [libs]   [libs]
[ОС]     [ОС]     [ОС]             ──────── Docker ─────────
─────── гіпервізор ──────          ОС сервера (одне ядро)
        залізо                             залізо
```

| | Віртуальна машина | Контейнер |
|---|---|---|
| що всередині | **ціла ОС** зі своїм ядром | лише застосунок і бібліотеки |
| розмір | гігабайти | десятки–сотні мегабайтів |
| старт | хвилини | секунди |
| ізоляція | сильна | слабша: ядро спільне |
| на сервері вміщається | одиниці–десятки | десятки–сотні |
| інструменти | Hyper-V, VMware, Proxmox, KVM | Docker, Docker Compose, Kubernetes |

Мінімальний `Dockerfile` для Django (уроки 18–19):

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
```

На практиці їх поєднують: у хмарі орендують **віртуальну машину**
(EC2), а в ній запускають **контейнери**.

**Важливо:**

- дані всередині контейнера зникають разом із ним → **volumes** для
  БД і `media/`;
- `.env`, `.venv/`, `.git/` — у `.dockerignore`, інакше секрети
  потраплять в образ;
- Linux-контейнери на Windows працюють усередині невеликої віртуальної
  машини (WSL 2);
- образ (image) — шаблон, контейнер — запущений екземпляр з нього.

Як у 1С: віртуальна машина — окремий сервер зі своєю Windows під 1С;
контейнер — приблизно як окрема інформаційна база на спільному
сервері: своє наповнення, а «фундамент» спільний. Образ і контейнер —
шаблон конфігурації (`.dt`) і розгорнута з нього база.

### 11.1. Гіпервізор

**Гіпервізор** — програма, яка **створює і запускає віртуальні
машини**: ділить процесор, пам'ять, диски й мережу одного фізичного
сервера між ними та не дає їм заважати одна одній.

| Тип | Де стоїть | Приклади | Коли |
|---|---|---|---|
| **Тип 1** (bare metal) | прямо на залізі | Hyper-V, VMware ESXi, Proxmox (KVM), Xen | сервери, хмари |
| **Тип 2** (hosted) | як програма всередині звичайної ОС | VirtualBox, VMware Workstation | на своєму ПК для навчання і тестів |

```
Тип 1:  залізо → гіпервізор → віртуальні машини
Тип 2:  залізо → Windows → VirtualBox → віртуальні машини
```

- **host** — фізичний сервер, **guest** — віртуальна машина;
- **snapshot** — знімок стану ВМ, щоб відкотитися.

**Важливо:**

- процесор має підтримувати віртуалізацію (Intel VT-x / AMD-V), і її
  треба увімкнути в BIOS;
- віртуальних ядер і пам'яті можна роздати більше, ніж є фізично, але
  під навантаженням усі ВМ почнуть гальмувати;
- snapshot — **не бекап**: він лежить поруч із самою машиною;
- Hyper-V на Windows Server — тип 1, хоч і вмикається як роль уже
  встановленої Windows.

Як у 1С: сервер 1С і SQL часто живуть у віртуалках; для SQL пам'ять
краще виділяти фіксовано, а не динамічно.

---

## 12. Дев'ять кроків деплою (схема викладача, Paint, 21:34)

```
1) підготовка застосунку (app)
2) підготовка інфраструктури
3) підготовка docker image
4) передача image
5) env vars
6) run app
7) migrate
8) nginx
9) моніторинг
```

Команди в таблиці — доповнення до схеми (на дошці лише назви кроків).

| № | Крок | Що зробити | Команди / файли | Розділ | Як у 1С |
|---|---|---|---|---|---|
| 1 | **app** | прод-налаштування, залежності, тести | `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `LOGGING`; `manage.py test`; `check --deploy` | 1, 2 | перевірка конфігурації |
| 2 | **інфраструктура** | сервер (VM / хмара), Docker, PostgreSQL, Redis, домен, відкриті порти 80/443 | `A`-запис у DNS | 4, 10, 11 | сервер 1С + SQL |
| 3 | **docker image** | зібрати образ із кодом і залежностями | `Dockerfile`, `.dockerignore`, `docker build -t shop:1.0 .` | 11 | вивантажити `.cf` |
| 4 | **передача image** | доставити образ на сервер | `docker push` → `docker pull`, або `docker save` → `docker load` | — | передати `.cf` на сервер |
| 5 | **env vars** | покласти на сервер `.env` з секретами | `--env-file .env`, `env_file:` у compose | 9 | параметри бази |
| 6 | **run app** | запустити контейнери | `docker compose up -d`; всередині — gunicorn | 5–7 | запустити сервер |
| 7 | **migrate** | оновити структуру БД | `docker compose exec web python manage.py migrate` | — | оновити конфігурацію БД |
| 8 | **nginx** | вхід з інтернету: HTTPS, статика, проксі | `proxy_pass`, `location /static/`, редирект 80 → 443 | 1.2, 3 | публікація на веб-сервері |
| 9 | **моніторинг** | стежити, що все живе | логи, метрики, Sentry, `/health/` | 1.3, 1.4 | журнал реєстрації, лічильники |

### 12.1. Передача образу — два способи

```bash
# через реєстр (Docker Hub, GitHub Container Registry, AWS ECR)
docker tag shop:1.0 registry.example.com/shop:1.0
docker push registry.example.com/shop:1.0
# на сервері
docker pull registry.example.com/shop:1.0
```

```bash
# без реєстру — файлом
docker save -o shop.tar shop:1.0
# скопіювати на сервер (scp), там:
docker load -i shop.tar
```

**Важливо:**

- на схемі `migrate` стоїть після `run app`. Якщо новий код уже чекає
  нову колонку, між кроками 6 і 7 будуть помилки. Безпечніше спершу
  `docker compose run --rm web python manage.py migrate`, а потім
  `docker compose up -d`;
- перед міграцією на проді — **бекап бази**;
- на схемі немає `collectstatic`, а без нього nginx не матиме що
  віддавати: зазвичай його виконують під час збірки образу або разом з
  `migrate`, а папку статики роблять спільним volume для nginx;
- `.env` **не** кладуть в образ: образ однаковий для test і prod,
  різні лише змінні;
- образам давати версії (`shop:1.0`), а не тільки `latest` — інакше
  нема куди відкотитися.

---

## 13. Підсумок уроку

### 13.1. Головне

1. **Код один — налаштування різні.** Усе, що відрізняється або
   секретне, — у змінних середовища.
2. Прод-мінімум: `DEBUG = False`, `SECRET_KEY` зі змінної,
   `ALLOWED_HOSTS`, HTTPS-редирект, `LOGGING`.
3. Ланцюжок запиту: DNS → nginx → gunicorn → Django → PostgreSQL /
   Redis; фонові задачі — окремий воркер.
4. gunicorn: master стежить, воркери працюють; sync-воркер — один
   запит за раз.
5. Event loop і корутини — багато **очікувань** в одному потоці;
   перемикання кооперативне (`await`).
6. Деплой — 9 кроків: app → інфраструктура → image → передача →
   env vars → run → migrate → nginx → моніторинг.

### 13.2. Пастки уроку

| Пастка | Наслідок |
|---|---|
| `bool(os.environ.get("DEBUG"))` | `"False"` стає `True` |
| порожній `ALLOWED_HOSTS` на проді | `400 Bad Request` на все |
| `SECURE_SSL_REDIRECT` без `SECURE_PROXY_SSL_HEADER` за nginx | нескінченний редирект |
| `config.wsgi:app` (на дошці) замість `:application` | gunicorn не стартує |
| `time.sleep()` в `async def` | стоїть увесь event loop |
| `LocMemCache` при кількох воркерах | у кожного свій кеш |
| `.env` в git або в образі | секрети викрадені |
| міграція після запуску нового коду без бекапу | помилки, ризик для даних |

### 13.3. Питання для самоперевірки

1. Назвіть три налаштування `settings.py`, які обов'язково змінити перед
   деплоєм.
2. Сайт за nginx пише `ERR_TOO_MANY_REDIRECTS`. Чого бракує?
3. `gunicorn --workers 4`: скільки запитів одночасно обробить
   sync-gunicorn? Що з п'ятим?
4. Що робить `os.environ.setdefault('DJANGO_SETTINGS_MODULE', ...)`,
   якщо змінна вже задана?
5. Чим витісняюча багатозадачність відрізняється від кооперативної?
6. Що поверне виклик корутини без `await`?
7. Чим контейнер відрізняється від віртуальної машини? Що таке
   гіпервізор?
8. Чому `.env` не кладуть в образ?
9. У якому порядку ви виконаєте `migrate`, `docker compose up -d` і
   бекап бази?

### 13.4. Як у 1С — урок цілком

| Урок 33 | 1С |
|---|---|
| dev / staging / prod | база розробника / тестова / робоча |
| `DEBUG = False` | вимкнене налагодження на робочому сервері |
| `ALLOWED_HOSTS` | ім'я публікації на веб-сервері |
| gunicorn: master і воркери | `ragent` / `rmngr` і `rphost` |
| rqworker | фонові завдання |
| змінні середовища | параметри бази, константи з ключами |
| docker image | `.cf` / `.dt`, з якого розгортають |
| `migrate` | оновлення конфігурації бази даних |
| nginx | IIS / Apache з публікацією |
| моніторинг | журнал реєстрації, технологічний журнал |

---

## 14. Розбір ДЗ 33.1 — деплой bookshop (9 грудня 2026)

Завдання: GitHub Actions (flake8, black, pytest + coverage, Docker image →
Docker Hub), settings base/development/production, прод-налаштування
через `.env`, деплой на Railway/Heroku/Render з PostgreSQL і Redis у
хмарі, Gunicorn + WhiteNoise, health check, бейджі в README.

Основа — bookshop з ДЗ 31.1, копія в `Урок 33/homework`, гілка
`lesson_33`. Живий сайт:
https://bookshop-production-026af398.up.railway.app

### 14.1. Схема, яка вийшла

```text
git push (lesson_33)
   │
   ▼
GitHub Actions ──► lint: black --check, flake8
                   │
                   ▼
                   test: pytest --cov (сервіси postgres:16 і redis:7)
                   │            └─► бейдж покриття (гілка badges)
                   ▼
                   docker: build → push igormiro78/bookshop:<sha> і :latest
                   │
                   ▼
                   deploy: Railway API — «візьми образ <sha>» → deploy
                   │       → чекаємо /health/ = 200
                   ▼
Railway (контейнер: gunicorn + WhiteNoise)
   ├── PostgreSQL — Neon (Франкфурт)
   └── Redis      — Upstash (Франкфурт, rediss:// з TLS)
```

Хмара тут — **три різні сервіси**: застосунок у Railway, база в Neon,
кеш в Upstash. Вони знаходять одне одного лише за адресами з
`DATABASE_URL` і `REDIS_URL` — це і є «код один, налаштування різні».

### 14.2. Settings: пакет замість файлу

```text
bookshop/settings/
├── __init__.py        # порожній
├── base.py            # спільне: apps, middleware, БД, кеш, DRF, Celery
├── development.py     # DEBUG=True, debug_toolbar, лог у файл
└── production.py      # DEBUG=False, безпека, WhiteNoise-сховище
```

```python
# development.py
from .base import *  # noqa: F401,F403
from .base import INSTALLED_APPS, MIDDLEWARE, env

DEBUG = env.bool("DEBUG", default=True)
INSTALLED_APPS = [*INSTALLED_APPS, "debug_toolbar"]
```

- `BASE_DIR` став на рівень глибше: `Path(__file__).resolve().parent.parent.parent`.
- Хто що підхоплює за замовчуванням: `manage.py`, `celery.py`,
  `pytest.ini` → `development`; `wsgi.py`, `asgi.py`, Dockerfile →
  `production`. Перебити можна змінною `DJANGO_SETTINGS_MODULE`.
- `from .base import *` — єдине місце, де «зірочка» доречна; flake8
  глушимо `# noqa: F401,F403`, а потрібні імена імпортуємо явно.
- **Не змінювати словник з base на місці.** `DATABASES["default"]["CONN_MAX_AGE"] = 60`
  у production змінило б той самий об'єкт, який бачить development
  (це один словник). Правильно — новий словник:

```python
DATABASES = {
    "default": {
        **DATABASES["default"],
        "CONN_MAX_AGE": env.int("CONN_MAX_AGE", default=60),
        "CONN_HEALTH_CHECKS": True,
    },
}
```

### 14.3. Змінні середовища: django-environ

```python
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost"])
```

- Один рядок `DATABASE_URL` замість п'яти `POSTGRES_*` — так дають
  адресу всі хмари (Neon, Railway, Render, Heroku).
- `env.bool("DEBUG")` правильно розуміє `"False"` — пастка
  `bool("False") == True` з розділу 13.2 закрита.
- `read_env` **не перезаписує** змінні, які вже задані в оточенні
  (тест чи CI може підставити свої).

### 14.4. Production: безпека

```python
DEBUG = False
SECRET_KEY = env("SECRET_KEY")              # без default — впаде, якщо не задано
USE_HTTPS = env.bool("USE_HTTPS", default=True)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = USE_HTTPS
SECURE_REDIRECT_EXEMPT = [r"^health/$"]     # health check ходить по HTTP
SESSION_COOKIE_SECURE = USE_HTTPS
CSRF_COOKIE_SECURE = USE_HTTPS
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600) * USE_HTTPS
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
```

- `USE_HTTPS=False` — для локального `docker compose` по `http://localhost`:
  інакше secure-cookie не працюють і вхід ламається.
- Перевірка: `manage.py check --deploy` з прод-налаштуваннями. Лишилося
  тільки попередження W021 про HSTS preload — свідомо: preload для
  тимчасового домену `*.up.railway.app` не потрібен.
- На живому сайті заголовки видно через `curl -I`: HSTS, `X-Frame-Options:
  DENY`, `nosniff`, cookie з `Secure; HttpOnly`; `http://` → 301 на `https://`.

**Django 6.1 і пошта.** У 6.1 пошта налаштовується через `MAILERS`, а
старі `EMAIL_HOST` тощо **заборонено** поруч із ним:
`ImproperlyConfigured: Deprecated email settings are not allowed when MAILERS is defined`.
Тому змінні названо `SMTP_HOST`, `SMTP_USER`… А якщо SMTP не задано —
лишається консольний бекенд, і перевірку `mail.E001` вимкнено явно
(`SILENCED_SYSTEM_CHECKS`), а не мовчки.

### 14.5. Gunicorn і WhiteNoise

```python
# gunicorn.conf.py
bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"   # хмара сама каже порт
workers = int(os.getenv("WEB_CONCURRENCY", "3"))
threads = int(os.getenv("GUNICORN_THREADS", "2"))
timeout = 30
max_requests = 1000          # перезапуск воркера — захист від витоків пам'яті
max_requests_jitter = 100    # щоб не всі воркери перезапускались разом
accesslog = "-"              # лог у stdout — його збирає платформа
```

На безкоштовному плані 512 МБ: `WEB_CONCURRENCY=2`, інакше воркерів
стане `cpu*2+1` і пам'яті не вистачить.

WhiteNoise — роздача статики самим Django-процесом, без nginx:

```python
MIDDLEWARE = [..., "django.middleware.security.SecurityMiddleware",
              "whitenoise.middleware.WhiteNoiseMiddleware", ...]   # одразу після Security

STORAGES = {"staticfiles": {
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"}}
```

`collectstatic` — **при збиранні образу** (`RUN SECRET_KEY=build-only python manage.py collectstatic`),
у файлах хеш в імені (`style.4cd6b154ee9f.css`) і заголовок
`Cache-Control: max-age=315360000, immutable` — браузер кешує на рік,
а нова версія CSS має нове ім'я.

### 14.6. Health check

```python
def health(request: HttpRequest) -> JsonResponse:
    checks = {"database": check_database(), "cache": check_cache()}
    healthy = all(checks.values())
    return JsonResponse({...}, status=200 if healthy else 503)
```

- База — `SELECT 1`, кеш — `set` + `get`. Будь-який збій → `503`, і
  платформа не пустить нову версію в роботу.
- Тести: усе працює → 200; `connection.cursor` кидає виняток → 503;
  `cache.set` кидає виняток → 503 (через `unittest.mock.patch`).
- Платформа стукає на `/health/` зі своїм `Host`: Railway —
  `healthcheck.railway.app`. Його треба додати в `ALLOWED_HOSTS`, інакше
  Django відповість 400 і деплой «впаде», хоча сайт живий.

### 14.7. Dockerfile для продакшну

```dockerfile
ENV DJANGO_SETTINGS_MODULE=bookshop.settings.production
RUN SECRET_KEY=build-only python manage.py collectstatic --noinput \
    && useradd --create-home appuser && chown -R appuser /app
USER appuser                                   # не від root
HEALTHCHECK CMD python -c "...urlopen('http://localhost:8000/health/')"
CMD ["gunicorn", "bookshop.wsgi:application", "-c", "gunicorn.conf.py"]
```

`docker-entrypoint.sh` перед gunicorn робить `migrate` — на
безкоштовних планах окремої «pre-deploy команди» немає.

### 14.8. GitHub Actions

Файл має лежати **в корені репозиторію** (`.github/workflows/django.yml`),
а не в папці уроку — інакше GitHub його не бачить. Тому:

```yaml
on:
  push:
    branches: [lesson_33]
    paths: ["Урок 33/homework/**", ".github/workflows/django.yml"]
defaults:
  run:
    working-directory: "Урок 33/homework"
```

Ланцюжок через `needs:` — `lint → test → docker → deploy`; впав лінт —
тести навіть не запускаються.

- **Тести на справжніх PostgreSQL і Redis** — блок `services:` у job;
  `DATABASE_URL`/`REDIS_URL` вказують на `localhost`.
- `--cov-fail-under=80` — покриття нижче 80% валить збірку (у нас 98%).
- **Секрети** (`DOCKERHUB_TOKEN`, `RAILWAY_TOKEN`) — тільки
  `${{ secrets.… }}`; у логах GitHub їх маскує зірочками.
- Тег образу — `${{ github.sha }}`: деплоїться **саме той образ**, що
  пройшов тести, а не «якийсь latest».

### 14.9. Бейджі

| Бейдж | Звідки |
|---|---|
| build | `…/actions/workflows/django.yml/badge.svg?branch=lesson_33` — сам GitHub |
| coverage | workflow пише `coverage.json` у гілку `badges`, shields.io малює (`img.shields.io/endpoint?url=…`) |
| docker | `img.shields.io/docker/image-size/igormiro78/bookshop` |
| railway | `img.shields.io/website?url=…/health/` — онлайн чи ні |

### 14.10. Пастки, на які наступили

| Пастка | Що сталося | Як вирішили |
|---|---|---|
| `genbadge` у CI | `No module named 'pkg_resources'` — новий setuptools його прибрав | бейдж через JSON для shields.io, без пакета |
| ручний запуск workflow | `github.event_name` = `workflow_dispatch`, а умова була `== 'push'` — push образу пропускався | умова `!= 'pull_request'` |
| `.env` для compose з `db`/`redis` | `read_env` підхопив його і в звичайних тестах → 127 помилок «host db не знайдено» | файл для compose — `.env.docker` |
| Django 6.1 `MAILERS` | `EMAIL_HOST` поруч заборонено | змінні `SMTP_*` |
| Render | Blueprint, Postgres і навіть API (402) вимагають картку | Railway (trial без картки) |
| Render Root Directory | кирилиця `Урок 33` не проходить перевірку `^[A-Za-z0-9-_./ ]*$` | — (перейшли на Railway з готовим образом) |
| Railway health check | `Host: healthcheck.railway.app` → 400 | додали в `ALLOWED_HOSTS` при `RAILWAY_ENVIRONMENT` |
| `seed_shop` на проді | створює `admin/admin` і `pass12345` — відкрита адмінка | залили тільки категорії й книги |
| Neon: два рядки | `-pooler` (PgBouncer) не дружить з `CONN_MAX_AGE` і серверними курсорами | рядок **без** `-pooler` |
| Upstash: вкладка REST | це HTTP-API, не Redis-протокол | вкладка TCP, адреса `rediss://` (з TLS) |
| токени | повний показують **один раз**; у списку — `rlwy_wksp_****` | копіювати у вікні створення |

### 14.11. Секрети: як не засвітити пароль

- У GitHub — `gh secret set NAME` (питає значення прихованим вводом).
- На своєму ПК — файл, зашифрований Windows (DPAPI), розшифрувати
  може тільки ваш обліковий запис:

```powershell
Read-Host "що" -AsSecureString | ConvertFrom-SecureString |
    Set-Content "$env:USERPROFILE\.ssh\name.dpapi"
```

- Після роботи — файли видалити, тимчасові токени відкликати (Render
  API key, Railway account token). Лишаються тільки ті, якими працює CI.
- GitHub при вході через нього в сторонні сервіси вимагає **2FA** —
  QR-код і setup key не показувати нікому (це і є секрет).

### 14.12. Як у 1С

| ДЗ 33.1 | 1С |
|---|---|
| settings base / development / production | одна конфігурація, різні параметри робочої і тестової бази |
| GitHub Actions: lint → test → build → deploy | перевірка конфігурації → тести → збирання `.cf` → оновлення робочої бази |
| образ з тегом `<sha>` | `.cf` конкретної версії зі сховища |
| Docker Hub | сховище конфігурацій / каталог поставок |
| health check `/health/` | перевірка, що база відкривається і сервіс публікації відповідає |
| Neon / Upstash окремо від Railway | СУБД на окремому сервері від сервера 1С |
| секрети в `secrets` / DPAPI | паролі не в модулях, а в захищеному сховищі |

### 14.13. Питання для самоперевірки

1. Чому `.github/workflows` лежить у корені репозиторію, а не в
   `Урок 33/homework`? Як тоді job потрапляє в папку проєкту?
2. Що станеться з `development`, якщо в `production.py` написати
   `DATABASES["default"]["CONN_MAX_AGE"] = 60`?
3. Навіщо `SECURE_REDIRECT_EXEMPT = [r"^health/$"]`?
4. Чому деплоїмо образ з тегом `<sha>`, а не `latest`?
5. Чим рядок Neon з `-pooler` відрізняється від рядка без нього? Який
   брати для Django з `CONN_MAX_AGE`?
6. Чому `seed_shop` не можна запускати на публічному проді?
7. Health check повертає 400, а сайт у браузері відкривається. Що
   перевірити першим?

<details>
<summary>Відповіді</summary>

1. GitHub шукає workflow тільки в корені. У job —
   `defaults.run.working-directory: "Урок 33/homework"`, у docker —
   `context: Урок 33/homework`.
2. Змінився б той самий словник, що й у base/development (`import *` не
   копіює, а дає посилання) — налаштування «протекли» б у dev і тести.
3. Платформа перевіряє здоров'я по HTTP всередині мережі; редирект 301
   на HTTPS вона вважала б помилкою.
4. `<sha>` — той самий образ, що пройшов тести в цьому запуску; `latest`
   могли перезаписати, і платформа могла б узяти старий з кешу.
5. `-pooler` іде через PgBouncer у режимі транзакцій: тримати з'єднання
   (`CONN_MAX_AGE`) і серверні курсори він не вміє. Беремо прямий — без
   `-pooler`.
6. Він створює суперкористувача `admin` / `admin` — будь-хто зайде в
   адмінку.
7. `ALLOWED_HOSTS`: перевірка платформи приходить зі своїм `Host`
   (у Railway — `healthcheck.railway.app`).

</details>

---

## 15. Перездача ДЗ 33.1 — frontend на Bootstrap і обкладинки (9 грудня 2026)

Зауваження викладача: «Попрацюйте з frontend-частиною краще.
Використовуйте Bootstrap або аналогічні фреймворки». Бекенд, деплой і
тести він прийняв — переробляли тільки вигляд.

Коміти в `lesson_33`: `e257a37` (Bootstrap, crispy-forms, обкладинки з
Open Library), `a1475cf` (свої обкладинки в static, favicon). Після push
CI сам прогнав тести і задеплоїв на Railway.

### 15.1. Deploy link — що це

**Deploy link** — адреса, за якою застосунок відкривається з інтернету
після деплою:

```text
http://127.0.0.1:8000                                   # тільки на моєму ПК
https://bookshop-production-026af398.up.railway.app     # з будь-якого пристрою
```

`127.0.0.1` — «цей комп'ютер»: у викладача він веде на його власний ПК.
Тому для здачі потрібні дві посилання: **код** (GitHub, гілка) і **деплой**
(живий сайт).

Як у 1С: файлова база на диску проти бази, опублікованої на веб-сервері
(`https://server/base/`).

### 15.2. Bootstrap: що підключили і де

Bootstrap — готовий набір CSS-класів і JS-компонентів. Свій CSS майже не
пишемо, а додаємо класи до HTML.

Підключення з CDN у `templates/base.html` (версії зафіксовані):

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.9/dist/css/bootstrap.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.13.2/font/bootstrap-icons.min.css">
<link rel="stylesheet" href="{% static 'css/style.css' %}">   <!-- свої стилі ПІСЛЯ Bootstrap -->
...
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.9/dist/js/bootstrap.bundle.min.js"></script>
```

- `viewport` — без нього на телефоні сторінка показується «зменшеним
  десктопом», адаптивність не працює.
- `bootstrap.bundle` — JS разом з Popper: потрібен для бургер-меню,
  випадного меню користувача і кнопки закриття повідомлень.
- Свій `style.css` — після Bootstrap, щоб його правила перемагали.

Основні класи, які знадобились:

| Що | Класи |
|---|---|
| меню | `navbar navbar-expand-lg navbar-dark bg-dark`, `navbar-toggler` + `collapse` (бургер на телефоні) |
| сітка каталогу | `row row-cols-1 row-cols-sm-2 row-cols-lg-3 g-4` → 1 / 2 / 3 картки в ряд |
| картка книги | `card h-100 shadow-sm`, `card-body`, `card-footer`, `stretched-link` (клік по всій картці) |
| кнопки | `btn btn-primary`, `btn-outline-danger`, `btn-sm`, `btn-lg`, `w-100` |
| форма пошуку | `input-group` + `form-control` + кнопка |
| таблиця кошика | `table align-middle`, `table-responsive` |
| пагінація | `pagination`, `page-item active`, `page-link` |
| повідомлення | `alert alert-success alert-dismissible fade show` + `btn-close` |
| відступи / flex | `mb-3`, `py-4`, `gap-2`, `d-flex justify-content-between align-items-center` |
| сховати на телефоні | `d-none d-md-table-cell`, `d-none d-md-inline` |
| притиснути футер донизу | `body.d-flex.flex-column.min-vh-100` + `main.flex-grow-1` + `footer.mt-auto` |

Теги повідомлень Django → кольори Bootstrap: `success`, `info`, `warning`
збігаються, а `error` треба перетворити на `danger`:

```django
<div class="alert alert-{% if message.tags == 'error' %}danger{% else %}{{ message.tags|default:'info' }}{% endif %}">
```

### 15.3. Форми: django-crispy-forms

`{{ form.as_p }}` дає голі `<input>` без класів. Щоб не прописувати
`class="form-control"` кожному полю, ставимо crispy:

```text
# requirements.txt
django-crispy-forms==2.7
crispy-bootstrap5==2026.9
```

```python
# settings/base.py
INSTALLED_APPS = [..., "crispy_forms", "crispy_bootstrap5", ...]
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"
```

```django
{% load crispy_forms_tags %}
{{ form|crispy }}                              {# уся форма #}
{{ cart_form.quantity|as_crispy_field }}       {# одне поле #}
```

Crispy сам додає `form-control` / `form-select`, підписи, зірочку
обов'язкового поля і червоні помилки `is-invalid`.

Ловушка: `as_crispy_field` обгортає поле в `div.mb-3`. У рядку «кількість +
кнопка» через цей відступ кнопка з'їжджає — прибрали в CSS:

```css
.add-to-cart .mb-3 {
    margin-bottom: 0 !important;
}
```

### 15.4. Обкладинки: поле, а не ImageField

Чому не `ImageField` з завантаженням файлу: у Railway файлова система
контейнера **одноразова** — при кожному деплої створюється новий
контейнер, і завантажені в `media/` файли зникають. Для `ImageField` на
проді потрібне окреме сховище (S3, Cloudinary).

Тому зберігаємо **рядок**: або посилання на картинку в інтернеті, або
шлях до картинки в `static/` (вона потрапляє в Docker-образ і не
зникає).

```python
# shop/models.py
from django.templatetags.static import static


class Book(models.Model):
    ...
    cover_url = models.CharField(_("обкладинка"), max_length=300, blank=True)

    @property
    def cover_src(self) -> str:
        """Адреса обкладинки."""
        if not self.cover_url or "://" in self.cover_url:
            return self.cover_url          # зовнішнє посилання — як є
        try:
            return static(self.cover_url)  # "img/covers/kobzar.jpg" → "/static/img/covers/kobzar.<hash>.jpg"
        except ValueError:
            return ""                      # файла немає в маніфесті → заглушка, а не 500
```

```django
<div class="book-cover">
    {% if book.cover_src %}
        <img src="{{ book.cover_src }}" alt="{{ book.title }}" loading="lazy">
    {% else %}
        <i class="bi bi-book"></i>
    {% endif %}
</div>
```

- Спершу поле було `URLField`, але `URLValidator` не пропускає шлях
  `img/covers/...` без `https://` — менеджер не зміг би зберегти книгу у
  формі. Тому `CharField` (міграція `0005`).
- `try/except ValueError`: на проді `CompressedManifestStaticFilesStorage`.
  `static()` шукає файл у `staticfiles.json` і, якщо його немає, кидає
  `ValueError` → вся сторінка впала б з 500. У development звичайний
  storage, там помилки немає — тому тест підміняє `url` через
  `monkeypatch`.
- На проді адреса виходить з хешем: `/static/img/covers/kobzar.bcc127313e29.jpg` —
  браузер може кешувати її «назавжди», а після зміни файлу хеш інший.
- В API — `cover_src = serializers.CharField(read_only=True)`: клієнту
  одразу готова адреса.

`object-fit: contain` — картинка вписується в блок, не обрізається і не
розтягується:

```css
.book-cover img {
    height: 100%;
    max-width: 100%;
    object-fit: contain;
}
```

### 15.5. Дані на проді — через міграцію

На проді 12 книг, а доступу до бази з ПК немає (і не треба). Але
`docker-entrypoint.sh` при старті робить `migrate` — тож дані можна
оновити **data-міграцією**: вона один раз виконається при деплої.

```python
# shop/migrations/0005_alter_book_cover_url.py
OLD_COVERS = ["", "https://covers.openlibrary.org/b/id/11215279-L.jpg"]


def update_covers(apps, schema_editor) -> None:
    """Обкладинки зі статики."""
    Book = apps.get_model("shop", "Book")          # історична модель, не import
    for title, url in BOOK_COVERS.items():
        if "://" not in url:
            Book.objects.filter(title=title, cover_url__in=OLD_COVERS).update(
                cover_url=url
            )


class Migration(migrations.Migration):
    operations = [
        migrations.AlterField(...),
        migrations.RunPython(update_covers, migrations.RunPython.noop),
    ]
```

- `apps.get_model`, а не `from shop.models import Book`: у міграції модель
  має бути такою, якою вона була **на цьому кроці**.
- Фільтр `cover_url__in=OLD_COVERS` — не перезаписуємо те, що менеджер
  уже ввів руками.
- `RunPython.noop` — щоб міграцію можна було відкотити.
- Перевірка перед push: локально `migrate shop 0004` → вставити книги
  «як на проді» → `migrate` → подивитись результат.
- `seed_shop` теж бере обкладинки з `BOOK_COVERS`: на чистій базі
  міграція виконується **до** seed і книг ще не бачить.

### 15.6. Пастки, на які натрапили

| Пастка | Що відбувається | Рішення |
|---|---|---|
| `{% csrf_token %}` всередині `{% cache %}` | у кеш потрапить чужий токен → «CSRF verification failed» | форми — **поза** кешованим фрагментом |
| `.update()` у міграції | сигнали `post_save` не викликаються → фрагменти в Redis не скидаються | старий вигляд до кінця `CACHE_TTL` (300 с) |
| `runserver --noreload` | шаблони закешовані, правки не видно | перезапустити сервер |
| `makemessages` по всьому проєкту | у `.po` налізли чужі рядки з `#, fuzzy` (неправильні переклади) | відкотити, нові рядки дописати руками, `msgfmt` |
| картинки Open Library | редірект на archive.org, вантажаться 1–3 с; `loading="lazy"` — скріншот до завантаження порожній | своя картинка в `static/` вантажиться одразу |
| `favicon.ico` 404 у консолі | браузер сам просить іконку | `<link rel="icon" href="{% static 'img/favicon.svg' %}">` |
| категорія в картці | N+1: запит на кожну книгу | `Book.objects.select_related("category")` |

Що тести тримали: `test_i18n` перевіряє тексти «Page 1 of 1», «Add to
cart» — тому при переверстці **msgid не міняли**, лише обгортали їх у нові
теги.

### 15.7. Як у 1С

| Frontend ДЗ 33.1 | 1С |
|---|---|
| Bootstrap-класи замість свого CSS | стилі й шрифти з конфігурації замість ручного кольору кожного поля |
| `row-cols-*`, `d-none d-md-*` | адаптивна форма: групування і «Видимість» для мобільного клієнта |
| crispy `{{ form\|crispy }}` | автоматично згенерована форма об'єкта |
| `cover_url` + `static/` | картинка в загальних картинках конфігурації проти посилання на зовнішній файл |
| data-міграція при деплої | обробник оновлення в БСП (`ОбновлениеИнформационнойБазы`), виконується при оновленні бази |
| `try/except` у `cover_src` | `Попытка ... Исключение` навколо отримання картинки — форма відкривається і без неї |

### 15.8. Питання для самоперевірки

1. Навіщо `<meta name="viewport">` і що буде на телефоні без нього?
2. Чому свій `style.css` підключаємо після Bootstrap?
3. Чому на Railway не можна просто зробити `ImageField` з `upload_to`?
4. Чим `URLField` завадив зберігати `img/covers/kobzar.jpg`?
5. Чому `static()` на проді може кинути `ValueError`, а локально ні?
6. Чому в міграції `apps.get_model`, а не імпорт моделі?
7. Що станеться, якщо `{% csrf_token %}` опиниться всередині
   `{% cache %}`?

<details>
<summary>Відповіді</summary>

1. Без нього мобільний браузер малює сторінку шириною ~980 px і
   зменшує — брейкпоінти `sm/md/lg` не спрацьовують.
2. Правило з однаковою специфічністю перемагає те, що пізніше. Інакше
   Bootstrap перезапише наші стилі.
3. Контейнер одноразовий: після кожного деплою `media/` порожня. Потрібне
   зовнішнє сховище (S3, Cloudinary).
4. `URLValidator` вимагає схему (`https://`) — форма не пройшла б
   валідацію.
5. На проді `ManifestStaticFilesStorage` шукає файл у `staticfiles.json`;
   в development звичайний storage просто склеює `STATIC_URL` + шлях.
6. Міграція має працювати з моделлю такою, якою вона була на цьому кроці;
   поточна модель могла вже змінитись (нові поля, яких ще немає в базі).
7. Усім користувачам віддасться той самий токен з кешу → POST-форми
   падатимуть з 403 CSRF.

</details>
