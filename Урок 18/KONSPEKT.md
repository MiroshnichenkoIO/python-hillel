# Урок 18 — Docker: контейнеризація Python-додатків

Конспект розібраного. Поповнюється по ходу заняття.

Усі цифри — з реальних прогонів 13 жовтня 2026 (Docker Desktop, Engine
29.1.3, Compose v5.0.0, WSL2). Практика — `Урок 18/практика/`.

---

## 0. Повторення уроку 17 — дебагінг, оптимізація та middleware

### 0.1. Дебагінг — п'ять кроків

| # | Крок | Приклад з уроку |
|---|---|---|
| 1 | **симптом** | на головній `core11` 52 статті — і 53 SQL-запити |
| 2 | **відтворити** | тест-клієнт + `CaptureQueriesContext` → стабільно 53 |
| 3 | **знайти місце** | 53 однакові `SELECT … FROM auth_user` = `{{ article.author }}` у циклі |
| 4 | **причина** | `ForeignKey` вантажиться ліниво (N+1) |
| 5 | **виправити й перевірити** | `select_related("author")` → 3 запити |

Пастка новачка — міняти код навмання. Спочатку **подивитися**, потім
виправляти.

### 0.2. Traceback

Читати **знизу вгору**: останній рядок — **що** зламалось, вище — **де**,
ще вище — хто кого викликав. Шукати перший знизу кадр зі **свого** коду.
`During handling of the above exception…` — справжня причина у
**верхньому** блоці.

### 0.3. Інструменти

| Інструмент | Коли |
|---|---|
| жовта сторінка (`DEBUG=True`) | лише розробка |
| `print()` | швидко, але в консоль сервера |
| `logging` + `LOGGING` | працює й на проді |
| `breakpoint()` / дебагер PyCharm / VS Code (`launch.json`) | зупинка на рядку, змінні |
| `manage.py shell` (`-c "…"`) | спробувати ORM руками; пише в **справжню** базу |
| `django-debug-toolbar` | SQL, час, шаблони прямо на сторінці |

### 0.4. Шлях запиту і middleware

```
запит → middleware ↓ (усі «ДО») → URL → process_view → view
      ← middleware ↑ (усі «ПІСЛЯ») ← відповідь
```

- middleware, що сам повернув відповідь, — нижчі шари й view пропущені;
- помилка у view → `process_exception` → 500;
- свій middleware: `__init__(get_response)` раз на старті, `__call__`
  на кожен запит, **обов'язково** повернути `response`.

### 0.5. Оптимізація

- N+1 спричиняє не модель, а **звернення до зв'язку в шаблоні**;
- `select_related` (FK, 1:1 — JOIN) / `prefetch_related` (M2M, зворотні —
  другий запит);
- правило з 3.15: оптимізацію підбирають під те, що **реально виводить
  шаблон**, і перевіряють лічильником, а не «на око».

### 0.5a. Способи оптимізації — заміряно на `ministore`

Суть одна: **рідше ходити в базу і брати лише потрібне**. Цифри —
`CaptureQueriesContext` на `Урок 17/практика/ministore` (100 товарів),
лише читання, база не змінилась.

| Спосіб | Погано | Добре |
|---|---|---|
| `select_related` (FK, 1:1 — JOIN) | `p.category.name` у циклі — **101** SQL | **1** |
| `prefetch_related` (зворотні, M2M) | `p.reviews.all()` у циклі — **101** | **2** |
| `annotate(Avg, Count)` — рахує база | `p.reviews.aggregate(...)` у циклі — **101** | **1** |
| `count()` | `len(qs)` → `SELECT id, category_id, name, …` усі рядки | `SELECT COUNT(*)` |
| `exists()` | `if qs:` → теж усі рядки | `SELECT 1 … LIMIT 1` |
| `only` / `values_list` | `SELECT` усіх колонок | `SELECT id, name, price` / `SELECT name` |
| `update()` / `bulk_create()` пачкою | 20 товарів по одному — **21** | **2** (список id + один `UPDATE`) |
| кеш QuerySet | `qs.all()` щоразу — новий запит | та сама змінна вдруге — **0** |
| індекс | `WHERE price > 1000` → `SCAN store_product` | `WHERE is_active=1 ORDER BY name` → `SEARCH … USING INDEX product_active_name_idx` |
| кеш Django | — | `@cache_page`, `{% cache %}`, `cache.get/set` (не заміряли) |
| пагінація | весь склад на сторінку | `Paginator` → `LIMIT 12 OFFSET …` |

**Пастка, перевірено:** `only("name")`, а в циклі `p.stock` — **101**
запит: за кожне відкладене поле — окремий похід.

`update()` і `bulk_create()` **не викликають** `save()` і сигнали.

Порядок роботи: **виміряти → знайти → полікувати під те, що виводить
шаблон → виміряти знову**.

| 1С | Django |
|---|---|
| запит у циклі | N+1 |
| `ЛЕВОЕ СОЕДИНЕНИЕ` | `select_related` |
| пакетний запит / тимчасова таблиця по посиланнях | `prefetch_related` |
| `СГРУППИРОВАТЬ ПО` + `СРЕДНЕЕ` | `annotate(Avg(...))` |
| `ВЫБРАТЬ ПЕРВЫЕ 1` | `exists()` |
| не «через крапку», а потрібні поля | `only` / `values_list` |
| індексування реквізиту | `Meta.indexes`, `db_index=True` |
| повторне використання значень | кеш |

### 0.5b. Middleware — які є інструменти

Список — з вихідників Django 6.1.1 у `.venv`.

**Стандартні 7** (ставить `startproject`): `SecurityMiddleware` (HTTPS,
HSTS), `SessionMiddleware` (`request.session`), `CommonMiddleware`
(`APPEND_SLASH`), `CsrfViewMiddleware` (403 без токена),
`AuthenticationMiddleware` (`request.user`, **після** Session),
`MessageMiddleware` (`messages`), `XFrameOptionsMiddleware`
(clickjacking). Вниз ідуть зверху списку, вгору — знизу.

**Вбудовані, вмикаються руками:**

| Middleware | Коли |
|---|---|
| `GZipMiddleware` | стискати відповіді |
| `ConditionalGetMiddleware` | ETag/Last-Modified → **304** |
| `LocaleMiddleware` | мова за браузером / URL |
| `UpdateCacheMiddleware` + `FetchFromCacheMiddleware` | кеш усього сайту (перший — вгорі, другий — внизу) |
| `LoginRequiredMiddleware` (5.1+) | увесь сайт лише для тих, хто увійшов; виняток — `@login_not_required` |
| `ContentSecurityPolicyMiddleware` (6.0+) | заголовок CSP |
| `BrokenLinkEmailsMiddleware` | лист адміну про биті посилання |
| `CurrentSiteMiddleware` | `request.site` |
| `RedirectFallbackMiddleware` / `FlatpageFallbackMiddleware` | на 404 — редирект / «плоска» сторінка з адмінки |
| `RemoteUserMiddleware` | вхід, зроблений зовнішнім веб-сервером |

**Сторонні, які вже ставили:** `DebugToolbarMiddleware` (урок 17),
`AccountMiddleware` allauth (урок 16), `WhiteNoiseMiddleware` (урок
18); ще поширений `CorsMiddleware` (`django-cors-headers`).

**Свій — п'ять «дверей»:** `__init__(get_response)` (раз на старті;
`raise MiddlewareNotUsed` — вимкнути себе), `__call__` до/після view,
`process_view` (view вже відома), `process_exception` (view впала),
`process_template_response` (контекст ще можна змінити). Будь-яка
двері може сама повернути відповідь. Можна писати і функцією
(замикання).

**Middleware для однієї view — декоратори:** `@cache_page`,
`@gzip_page`, `@csrf_exempt`/`@csrf_protect`,
`@xframe_options_exempt`, `@login_not_required`,
`decorator_from_middleware(Свій)`. Для ASGI —
`sync_only_middleware` / `async_only_middleware` /
`sync_and_async_middleware`.

| 1С | Django |
|---|---|
| `ПередНачаломРаботыСистемы` | `__call__` «до» |
| підписка на подію для всіх документів | middleware на всі view |
| загальний обробник HTTP-сервісу | `process_view` |
| `Попытка … Исключение` навколо всього | `process_exception` |
| розширення `&Перед` на одну процедуру | декоратор на одну view |

### 0.6. `ministore` викладача

`Category` 1:N `Product` (`PROTECT`) 1:N `Review` (`CASCADE`), команда
`seed_store` (100 товарів, `get_or_create` + `defaults`), `product_list`
(пошук, фільтр, `Paginator` 12, `{% querystring %}`), `product_detail`
(за slug), debug-toolbar. SQLite, `runserver` на 8017.

### 0.7. Питання для самоперевірки

1. Чому «міняти код, поки не запрацює» — не дебагінг?
2. Traceback закінчується `AttributeError: 'NoneType' object has no
   attribute 'title'`. Звідки починаєте шукати і що шукаєте?
3. Чим `print()` гірший за `logging` на проді?
4. У списку товарів `select_related("category")`, а шаблон категорію не
   виводить. Скільки запитів з ним і без? Що робить JOIN тоді?
5. Middleware повернув відповідь, не викликавши `get_response`. Чи
   спрацює view? Чи спрацюють middleware **вище** нього на шляху назад?
6. Чому забутий `breakpoint()` на сервері — це «запит висить вічно»?

### 0.8. Місток до уроку 18 — «а в мене працює»

Щоб запустити `ministore` на іншій машині, зараз треба відтворити
**все оточення руками**. Що ми вже ловили за курс:

| Проблема | Де бачили |
|---|---|
| два venv: VS Code дивиться в `.venv-1`, де немає allauth → `ModuleNotFoundError` | уроки 6, 17 |
| порт 8000 зайнятий чужим сервісом | з уроку 7 |
| PostgreSQL ставити нативно немає прав → підняли в Docker | урок 8 |
| SQLite не вміє `LOWER` кирилиці, `FOR UPDATE` — PostgreSQL вміє | урок 11 |
| `DEBUG=True` і секретний ключ прямо в `settings.py` | уроки 16–17 |
| `runserver` — «Do not use it in a production setting» | урок 10 |

Docker вирішує це одним рухом: **оточення описується файлом** і
приїжджає разом із кодом. Перевірено на `01_hello` — той самий скрипт:

| | Windows (`.venv`) | контейнер `python:3.12-slim` |
|---|---|---|
| Python | 3.12.9 | 3.12.14 |
| ОС | Windows-2022Server | Linux … WSL2 … glibc 2.41 |
| ім'я машини | `DEV` | `76ac6824fd32` (id контейнера, щоразу нове) |

Мета уроку: `ministore` → **образ** → `docker compose up` піднімає
сайт + PostgreSQL однією командою на будь-якій машині з Docker.

---

## 1. Що таке Docker і навіщо

**Docker** — інструмент, що пакує програму **разом з усім, що їй
потрібно** (інтерпретатор, бібліотеки, системні пакети, налаштування),
в один **образ**, і запускає його ізольовано як **контейнер**.

### 1.1. Контейнер проти віртуальної машини

| | Віртуальна машина | Контейнер |
|---|---|---|
| що всередині | ціла ОС зі своїм ядром | лише файли програми + бібліотеки |
| ядро | своє | **спільне** з хостом (Linux) |
| старт | хвилини | секунди (`hello` — менше 1 с) |
| розмір | гігабайти | `python:3.12-slim` — 179 МБ |
| ізоляція | сильніша | процеси, файлова система, мережа — окремі |

На Windows контейнери Linux працюють усередині легкої VM WSL2 — тому
`platform.platform()` у контейнері показав `microsoft-standard-WSL2`.

### 1.2. Як у 1С

| 1С | Docker |
|---|---|
| дистрибутив: платформа потрібної версії + `.cf` | **образ** (image) — усе в одному, версія зафіксована |
| розгорнута інформаційна база, що працює | **контейнер** (container) |
| каталог файлової бази / база на SQL-сервері окремо | **том** (volume) — дані живуть окремо від контейнера |
| сервер 1С + SQL-сервер + веб-сервер публікації | кілька контейнерів у `docker-compose.yml` |
| «Конфигурация → Сохранить в файл» | `docker build` |
| інструкція адміністратору «що поставити» | `Dockerfile` — та сама інструкція, але її виконує машина |

Відмінність: у 1С платформу ставлять на сервер **один раз** для всіх баз.
У Docker кожен контейнер везе **свій** Python потрібної версії — дві
програми з Python 3.10 і 3.12 не заважають одна одній.

### 1.3. Що Docker **не** робить

- не робить код швидшим і не виправляє помилки;
- не зберігає дані сам: усе, що програма записала в контейнер, зникає
  разом з ним, якщо не винести в **том** (див. 9.4);
- не замінює `requirements.txt` — він його **використовує**.

---

## 2. Ключові поняття

| Термін | Що це | Аналогія |
|---|---|---|
| **образ** (image) | незмінний шаблон: файли + метадані (що запускати) | форма для випічки |
| **контейнер** (container) | запущений екземпляр образу зі своїм шаром для запису | пиріг з форми |
| **шар** (layer) | результат однієї інструкції `Dockerfile`; кешується | поверх торта |
| **Dockerfile** | рецепт збірки образу | рецепт |
| **реєстр** (registry) | сховище образів; Docker Hub — публічний | склад форм |
| **тег** | версія образу: `python:3.12-slim`, `postgres:16` | етикетка |
| **том** (volume) | сховище даних поза контейнером | комора |
| **мережа** (network) | контейнери бачать одне одного **за ім'ям сервісу** | внутрішній телефон |
| **порт** `-p 8018:8000` | хост:контейнер — двері назовні | вивіска з номером |

Один образ → скільки завгодно контейнерів. `hello-py` запустили двічі —
два різні контейнери (`76ac6824fd32`, `6fc99557d58f`).

**Клас і об'єкт:** образ — як клас, контейнер — як екземпляр (урок 4).

---

## 3. Перший контейнер — `01_hello`

`практика/01_hello/hello.py` друкує версію Python, ОС та ім'я машини.

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY hello.py .

CMD ["python", "hello.py"]
```

| Інструкція | Що робить |
|---|---|
| `FROM` | базовий образ — з чого починаємо (тут Debian + Python 3.12) |
| `WORKDIR /app` | робоча папка всередині; створюється сама; далі всі шляхи від неї |
| `COPY hello.py .` | з папки на хості → у `/app` образу |
| `CMD` | що запускати при старті контейнера |

```powershell
cd "d:\PY\Урок 18\практика\01_hello"
docker build -t hello-py .
docker run --rm hello-py
```

- `-t hello-py` — ім'я (тег) образу;
- `.` — **контекст збірки**: папка, яку Docker бачить під час збірки;
  `COPY` бере файли лише з неї;
- `--rm` — видалити контейнер після завершення (інакше в
  `docker ps -a` накопичуються `Exited`).

**Варіанти** `slim` проти повного: `python:3.12` важить ~1 ГБ (є
компілятори), `python:3.12-slim` — 179 МБ. Для Django + `psycopg[binary]`
вистачає `slim`. `alpine` ще менший, але на ньому частина wheel-пакетів
збирається з вихідників — для Python його зазвичай не беруть.

### 3.1. Що всередині `python:3.12-slim` — подивились

```
$ docker history python:3.12-slim
87.6 MB   Debian 13 (trixie)          ← міні-Linux
 4.95 MB  apt-get install …           ← системні бібліотеки
41.4 MB   збірка Python 3.12.14       ← сам Python
16.4 kB   ярлики python, pip, idle …
   0 B    CMD ["python3"]
```

Завантажується 43 МБ (стиснено), на диску 179 МБ.

| Є | Деталі |
|---|---|
| Debian 13 | `sh`, `bash`, `apt`, 87 системних пакетів |
| Python | 3.12.14 у `/usr/local/bin`, стандартна бібліотека 34 МБ |
| `pip` | 25.0.1 — **єдиний** встановлений пакет |
| SQLite / OpenSSL | 3.46.1 / 3.5.7 |
| `ENV` | `PATH`, `LANG=C.UTF-8` (кирилиця без `-X utf8`), `PYTHON_VERSION`, `GPG_KEY` + `PYTHON_SHA256` (перевірка, що Python справжній) |
| за замовчуванням | `CMD ["python3"]`, користувач **root**, робоча папка `/` |

**Немає** (перевірено `command -v`): `gcc`, `make`, `git`, `curl`,
`wget`, `vim`, `nano`, `ps`, `ping`; `import tkinter` →
`ImportError: libtk8.6.so`. Тому пакет без готового wheel не
збереться: `psycopg[binary]` ставиться, а `psycopg2` (без `-binary`)
потребує `apt-get install gcc libpq-dev`. Так само у
`unified-server` доставляють `libxcb1` для OpenCV.

| Тег | Що | Коли |
|---|---|---|
| `python:3.12` | повний Debian з `gcc`, `git` | треба збирати пакети з вихідників |
| **`python:3.12-slim`** | див. вище | **за замовчуванням** для Django/FastAPI |
| `python:3.12-alpine` | musl, менше 60 МБ | рідко: багато wheel не підходять |
| `python:3.12.14-slim` | точна версія | патч-версія не зміниться сама при `docker pull` |

Наш `ministore-web` = 179 МБ основи + 80,9 МБ пакетів +
**123 КБ коду** + 193 КБ `appuser` = 274 МБ.

---

## 4. Основні команди

| Команда | Що робить |
|---|---|
| `docker build -t ім'я .` | зібрати образ із `Dockerfile` у поточній папці |
| `docker images` | список образів |
| `docker run --rm -it образ` | запустити і підключити термінал |
| `docker run -d --name web -p 8018:8000 образ` | у фоні, з ім'ям і портом |
| `docker run -e KEY=value --env-file .env …` | змінні оточення |
| `docker ps` / `docker ps -a` | запущені / усі контейнери |
| `docker logs -f web` | журнал (`-f` — стежити) |
| `docker exec -it web sh` | зайти всередину працюючого контейнера |
| `docker stop web` / `docker start web` | зупинити / запустити знову (дані в ньому лишаються) |
| `docker rm web` | видалити контейнер (його записи зникають) |
| `docker rmi образ` | видалити образ |
| `docker history образ` | шари і їхній розмір |
| `docker system df` / `docker system prune` | скільки місця зайнято / прибрати зайве |

**Важливо:** `docker run` щоразу створює **новий** контейнер. Щоб
повернутися до старого — `docker start`, а не `run`.

---

## 5. Dockerfile для Django — `ministore`

Проєкт скопійовано з `Урок 17/практика/ministore` (без `db.sqlite3`) у
`Урок 18/практика/ministore`.

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --create-home appuser \
    && chown -R appuser /app \
    && chmod +x /app/entrypoint.sh
USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "ministore.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
```

### 5.1. Рядок за рядком

| Рядок | Навіщо |
|---|---|
| `PYTHONUNBUFFERED=1` | `print`/логи йдуть у `docker logs` **одразу**, без буфера |
| `PYTHONDONTWRITEBYTECODE=1` | не писати `__pycache__` в образ |
| `PIP_NO_CACHE_DIR=1` | кеш pip не потрапляє в образ (менший розмір) |
| `COPY requirements.txt` **окремо, раніше** за код | кеш шарів, див. 5.2 |
| `RUN pip install` | виконується **під час збірки**, результат — шар 80,9 МБ |
| `COPY . .` | увесь проєкт (крім `.dockerignore`) |
| `useradd` + `USER appuser` | не запускати сайт від root: `whoami` у контейнері → `appuser` |
| `EXPOSE 8000` | лише **документація**; порт відкриває `-p`/`ports:` |
| `ENTRYPOINT` | скрипт, що виконується **перед** `CMD` (міграції, статика) |
| `CMD` | команда за замовчуванням; її можна замінити при запуску |

`RUN` — під час **збірки** (один раз), `CMD`/`ENTRYPOINT` — під час
**запуску** (кожного разу).

### 5.2. Кеш шарів — чому `requirements.txt` копіюють першим

Кожна інструкція — шар. Docker перевикористовує шар, якщо інструкція і
файли, які вона чіпає, не змінилися. Щойно один шар змінився — **усі
нижче** перебудовуються.

Перевірено: дописали рядок у `store/views.py` і перезібрали.

| Порядок у Dockerfile | `pip install` | Час збірки |
|---|---|---|
| `COPY . .` → `RUN pip install` | виконується **знову** | **14 с** |
| `COPY requirements.txt` → `pip install` → `COPY . .` | `CACHED` | **1 с** |

Код міняється часто, залежності — рідко. Тому рідкісне — вгору, часте —
вниз.

```
$ docker history ministore-web
0B      CMD ["gunicorn" …
0B      ENTRYPOINT ["/app/entrypoint.sh"]
0B      EXPOSE [8000/tcp]
0B      USER appuser
193kB   RUN useradd … chown … chmod
123kB   COPY . .
80.9MB  RUN pip install -r requirements.txt
12.3kB  COPY requirements.txt .
```

Образ `ministore-web` — 274 МБ = `python:3.12-slim` 179 МБ + наші шари.

### 5.3. `ENTRYPOINT` + `CMD` і `exec "$@"`

`entrypoint.sh`:

```sh
#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
```

- `set -e` — зупинитися на першій помилці (міграція впала → сайт не
  стартує з битою базою);
- `"$@"` — усе, що прийшло як `CMD` (`gunicorn …`);
- `exec` — gunicorn **замінює** shell і стає процесом №1: `docker stop`
  надсилає сигнал саме йому, і він коректно завершується.

Тому `docker compose run --rm web python manage.py migrate` теж спершу
проходить через `entrypoint.sh`, а потім виконує вашу команду замість
gunicorn.

**exec-форма проти shell-форми:**
`CMD ["gunicorn", "…"]` (JSON-масив) — запускається напряму.
`CMD gunicorn …` — через `/bin/sh -c`, процесом №1 стає shell, сигнали
до gunicorn можуть не дійти. Пишемо JSON-масив.

### 5.3a. Як читати `requirements.txt`

```dockerfile
COPY requirements.txt .               # занести список у /app (WORKDIR)
RUN pip install -r requirements.txt   # -r = read: назви пакетів З ФАЙЛУ
```

Без `-r` pip вирішив би, що `requirements.txt` — назва пакета.

| Запис у файлі | Значення |
|---|---|
| `# …` | коментар |
| `Django==6.1.1` | **рівно** ця версія — через рік збереться те саме |
| `>=`, `~=` | «не нижче» / «сумісна» — збірка може змінитися |
| `uvicorn[standard]` | **extras**: пакет + додаткові залежності (`uvloop`, `httptools`) |

У файлі — лише прямі залежності; pip доставляє і їхні (`asgiref`,
`sqlparse`…). Що реально в образі:

```powershell
docker run --rm ministore-web pip list
docker run --rm ministore-web pip show django   # Requires / Required-by
```

### 5.4. Пастка: CRLF у `entrypoint.sh`

Файл, збережений у Windows з кінцями рядків `\r\n`, перевірено:

```
$ docker run --rm ms-crlf
exec /app/entrypoint.sh: no such file or directory
```

Файл **є**, але Linux шукає інтерпретатор `/bin/sh\r` — і не знаходить.
Повідомлення збиває з пантелику. Ліки:

- у VS Code внизу праворуч `CRLF` → `LF`;
- у проєкті лежить `.gitattributes` з `*.sh text eol=lf` — git
  зберігатиме `.sh` з LF навіть на Windows.

---

## 6. `.dockerignore`

```
.git
.env
.venv
.venv-1
__pycache__/
*.pyc
db.sqlite3
staticfiles/
*.log
Dockerfile
docker-compose.yml
.dockerignore
```

Те саме, що `.gitignore`, але для `COPY . .`:

- **`.env` — секрети не потрапляють в образ.** Образ можна передати
  іншим/викласти в реєстр, а всередині — паролі;
- `.venv` — віртуальне оточення **Windows** у Linux однаково не
  працює, і воно важить сотні мегабайт;
- `db.sqlite3` — локальна база не повинна їхати в образ.

---

## 7. Налаштування з оточення — `settings.py`

Один образ має працювати і локально, і на сервері. Тому все, що
відрізняється між машинами, читається зі **змінних оточення**
(підхід *12-factor app*).

```python
import os

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-…',          # лише для локальної розробки
)

DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'

ALLOWED_HOSTS = os.environ.get(
    'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1'
).split(',')

if os.environ.get('POSTGRES_DB'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ['POSTGRES_DB'],
            'USER': os.environ.get('POSTGRES_USER', 'postgres'),
            'PASSWORD': os.environ.get('POSTGRES_PASSWORD', ''),
            'HOST': os.environ.get('POSTGRES_HOST', 'db'),
            'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        }
    }
else:
    DATABASES = {...sqlite3...}   # як було
```

- змінні оточення — **завжди рядки**: `os.environ.get('DJANGO_DEBUG')`
  поверне `'0'`, а `bool('0')` — `True`. Тому порівнюємо `== '1'`;
- без `POSTGRES_DB` проєкт, як і раніше, запускається на SQLite через
  `runserver` з `.venv` — нічого не зламали;
- debug-toolbar підключається **лише при `DEBUG`** (і в
  `INSTALLED_APPS`/`MIDDLEWARE`, і в `urls.py`), бо при `DEBUG=False`
  він не потрібен.

`.env` (не в git, не в образі) і `.env.example` (у git, зразок без
справжніх паролів):

```
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

POSTGRES_DB=ministore
POSTGRES_USER=ministore
POSTGRES_PASSWORD=ministore
POSTGRES_HOST=db
POSTGRES_PORT=5432
```

Ті самі `POSTGRES_*` читає і образ `postgres:16` — при першому старті
він створює базу й користувача саме з цими іменами.

---

## 8. Сервер і статика: gunicorn + whitenoise

### 8.1. Чому не `runserver`

`runserver` однопотоковий для розробки, перезапускається на кожну зміну
файлу і сам пише: «Do not use it in a production setting». У контейнері
— **gunicorn** (WSGI-сервер; той самий `ministore.wsgi:application`, що
з уроку 10):

```
[INFO] Starting gunicorn 26.2.0
[INFO] Listening at: http://0.0.0.0:8000 (1)
[INFO] Booting worker with pid: 9
[INFO] Booting worker with pid: 10
[INFO] Booting worker with pid: 11
```

`--workers 3` — три процеси обробляють запити паралельно. `(1)` — PID 1,
завдяки `exec "$@"`.

**`ministore.wsgi:application`** — адреса входу в сайт у форматі
**`модуль:змінна`**:

```
ministore.wsgi  :  application
папка/файл ministore/wsgi.py   змінна в ньому
```

```python
# ministore/wsgi.py — створив startproject
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ministore.settings')
application = get_wsgi_application()   # увесь сайт однією функцією
```

gunicorn робить по суті `from ministore.wsgi import application` і на
кожен запит викликає `application(environ, start_response)` — це і є
договір **WSGI** (уроки 6, 10). Той самий формат: `uvicorn main:app`
(FastAPI, урок 7; `unified-server`), `waitress-serve app:app` (Flask).
У `settings.py` та сама адреса через крапку:
`WSGI_APPLICATION = 'ministore.wsgi.application'` — її читає
`runserver`.

| Помилка | Наслідок |
|---|---|
| `ministore.wsgi.application` (крапка замість `:`) | `ModuleNotFoundError` |
| `ministore/wsgi.py:application` | шляхи й `.py` не пишуть |
| запуск не з папки з `manage.py` | пакет `ministore` не знайдено — тому `WORKDIR /app` |

### 8.2. `0.0.0.0`, а не `127.0.0.1`

Перевірено:

| Команда в контейнері (`-p 8019:8000`) | `curl 127.0.0.1:8019` з Windows |
|---|---|
| `runserver 8000` (= `127.0.0.1:8000`) | **000** — з'єднання немає |
| `runserver 0.0.0.0:8000` | **200** |

`127.0.0.1` всередині контейнера — це **сам контейнер**. Docker
пересилає порт на мережевий інтерфейс контейнера, а сервер слухає лише
loopback — запит не доходить. `0.0.0.0` = «слухати на всіх
інтерфейсах».

### 8.3. Статика при `DEBUG=False`

При `DEBUG=False` Django **не віддає** `/static/`. Потрібно:

1. `STATIC_ROOT = BASE_DIR / 'staticfiles'` — куди збирати;
2. `collectstatic` — у `entrypoint.sh`: «130 static files copied to
   '/app/staticfiles'»;
3. `whitenoise.middleware.WhiteNoiseMiddleware` одразу після
   `SecurityMiddleware` — віддає ці файли з gunicorn.

Перевірка: `/static/admin/css/base.css` → **200**, 24538 байт; адмінка
зі стилями. На великому проді статику віддає nginx, для навчального
проєкту whitenoise досить.

---

## 9. Docker Compose — сайт + PostgreSQL

### 9.1. Навіщо

Без compose — дві довгі команди `docker run` з купою прапорців, мережа
руками, порядок запуску руками. `docker-compose.yml` описує це один раз:

```yaml
services:
  db:
    image: postgres:16
    env_file: .env
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 10

  web:
    build: .
    env_file: .env
    ports:
      - "8018:8000"
    depends_on:
      db:
        condition: service_healthy

volumes:
  pgdata:
```

| Ключ | Що робить |
|---|---|
| `services` | контейнери проєкту; ім'я сервісу = ім'я в мережі |
| `image` / `build: .` | готовий образ з Docker Hub / зібрати з нашого `Dockerfile` |
| `env_file` | змінні з `.env` |
| `ports: "8018:8000"` | **хост:контейнер**; у браузері — `localhost:8018` |
| `volumes: pgdata:/var/lib/…` | дані Postgres живуть у томі, а не в контейнері |
| `healthcheck` | `pg_isready` кожні 5 с — «база готова приймати з'єднання?» |
| `depends_on … service_healthy` | `web` стартує **після** того, як `db` став `healthy` |
| `$$` | екранування: `$${POSTGRES_USER}` підставить shell **контейнера**, а не compose |

Без `condition: service_healthy` `depends_on` чекає лише **запуску**
контейнера `db`, а не готовності Postgres — і `migrate` може впасти з
`connection refused`, бо база ще ініціалізується.

### 9.2. Запуск

```powershell
cd "d:\PY\Урок 18\практика\ministore"
copy .env.example .env          # і поміняти секрети
docker compose up -d --build
docker compose exec web python manage.py seed_store
docker compose exec web python manage.py createsuperuser
```

Результат прогону:

```
Container ministore-db-1   Healthy
Container ministore-web-1  Started
Категорій доступно: 4
Створено товарів: 100
```

| URL (`localhost:8018`) | Код | Розмір |
|---|---|---|
| `/` | 200 | 3265 |
| `/?page=2` | 200 | 3373 |
| `/admin/` | 302 (на вхід) | 0 |
| `/static/admin/css/base.css` | 200 | 24538 |
| `/nope/` | 404 | **179** (коротка — `DEBUG=0`) |
| `/` з `Host: shop.example.com` | **400** (не в `ALLOWED_HOSTS`) | |

```
$ docker compose exec web python manage.py shell -c "from django.db import connection; from store.models import Product; print(connection.vendor, Product.objects.count())"
postgresql 100
```

### 9.3. Мережа: ім'я сервісу замість `localhost`

```
$ docker compose exec web getent hosts db
172.21.0.2      db
```

Compose створює мережу `ministore_default`, і кожен сервіс доступний за
своїм **ім'ям**. Тому `POSTGRES_HOST=db`. Перевірено з `localhost`:

```
connection to server at "127.0.0.1", port 5432 failed: Connection refused
```

`localhost` у контейнері `web` — це сам `web`, Postgres там немає.

Порівняйте з уроком 8: pgAdmin у контейнері підключався до Postgres
через `host.docker.internal` — бо вони **не були** в одній
compose-мережі. В одній мережі — просто ім'я сервісу.

### 9.4. Томи: що переживає перезапуск

| Дія | Товарів після |
|---|---|
| `docker compose down` → `up -d` | **100** — контейнери нові, том `pgdata` той самий |
| `docker compose down -v` → `up -d` | **0** — `Volume ministore_pgdata Removed` |

`-v` = «і томи теж». Це `DROP DATABASE` одним прапорцем.

### 9.5. Команди compose

| Команда | Що робить |
|---|---|
| `docker compose up -d --build` | зібрати (якщо змінилось) і запустити у фоні |
| `docker compose ps` | стан сервісів (`healthy`, порти) |
| `docker compose logs -f web` | журнал gunicorn |
| `docker compose exec web python manage.py …` | команда в **працюючому** `web` |
| `docker compose run --rm web …` | **новий** тимчасовий контейнер (через `entrypoint.sh`) |
| `docker compose stop` / `start` | зупинити / запустити, нічого не видаляючи |
| `docker compose down` | видалити контейнери й мережу, том лишається |
| `docker compose down -v` | + видалити томи (**дані бази зникнуть**) |

Змінили код → `docker compose up -d --build` (код **вшитий** в образ;
сам контейнер зміни не побачить). Для розробки код монтують томом
(`volumes: - .:/app`) і запускають `runserver` — це варіант для
розробки, не для проду.

---

## 10. Пастки — усі відтворені

| Симптом | Причина | Ліки |
|---|---|---|
| `exec /app/entrypoint.sh: no such file or directory` (файл є!) | CRLF у `.sh` | LF у редакторі, `.gitattributes` |
| `curl` до контейнера → 000 | сервер слухає `127.0.0.1` | `0.0.0.0:8000` |
| `Connection refused` до бази | `POSTGRES_HOST=localhost` | ім'я сервісу `db` |
| кожна збірка 14 с замість 1 с | `COPY . .` перед `pip install` | спершу `requirements.txt` |
| 400 Bad Request | хост не в `ALLOWED_HOSTS` | `DJANGO_ALLOWED_HOSTS` |
| дані бази зникли | `down -v` / немає тому | іменований том, без `-v` |
| змінив код — на сайті старе | код у образі | `up -d --build` |
| `DEBUG` завжди `True` | `bool('0') is True` | `== '1'` |
| паролі в образі | `.env` скопійовано `COPY . .` | `.env` у `.dockerignore` |

---

## 11. Словник 1С → Docker

| 1С | Docker |
|---|---|
| дистрибутив платформи + `.cf` | образ |
| розгорнута база, що працює | контейнер |
| каталог бази / SQL-сервер | том / сервіс `db` |
| інструкція адміністратору | `Dockerfile` |
| кластер: сервер 1С + СУБД + веб-публікація | `docker-compose.yml` |
| «Администрирование → Параметры» | змінні оточення, `.env` |
| публікація на IIS/Apache | `gunicorn` + `ports:` |
| журнал реєстрації | `docker compose logs` |
| обновление конфигурации БД | `migrate` у `entrypoint.sh` |

---

## 12. Питання для самоперевірки

1. Чим образ відрізняється від контейнера? Скільки контейнерів можна
   запустити з одного образу?
2. Чому `COPY requirements.txt` стоїть **до** `COPY . .`? Що станеться
   з часом збірки, якщо поміняти їх місцями?
3. Чим `RUN` відрізняється від `CMD`? Коли виконується кожен?
4. Навіщо `exec` в `exec "$@"`?
5. Сайт у контейнері запущено `runserver 8000`, порт проброшено, а
   браузер мовчить. Чому?
6. Чому в контейнері `web` хост бази — `db`, а не `localhost`?
7. Що переживе `docker compose down`, а що — ні? А `down -v`?
8. Чому `.env` є в `.dockerignore` і `.gitignore`, а `.env.example` — ні?
9. `DJANGO_DEBUG=0`, а `DEBUG = bool(os.environ.get('DJANGO_DEBUG'))`.
   Чому дорівнює `DEBUG`?
10. Навіщо `healthcheck` у `db`, якщо є `depends_on`?

---

## 13. За викладачем: `tech_store` — перший Dockerfile

Викладач відкрив **новий** проєкт `tech_store` (PyCharm, локально
Python 3.11, Django 5.2). Поки що лише `startproject` + папка
`templates` + `Dockerfile` + `requirements.txt`, застосунку ще немає.
Повторено в `Урок 18/практика/tech_store` (проєкт створено Django
5.2.18 — `startproject` усередині контейнера, бо в `.venv` Django 6.1.1).

### 13.1. Dockerfile викладача (як на екрані)

```dockerfile
FROM python:3.12

ENV PYTHONBUFFERED=1
WORKDIR / app

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
```

### 13.2. Дві помилки — перевірено збіркою

**Важно — `WORKDIR / app` з пробілом.** Docker бере весь рядок як
**одну** назву: робоча папка стає `"/ app"` (папка з пробілом на
початку імені в корені), а не `/app`:

```
RUN pwd            → / app
ls -d /app         → No such file or directory
```

`COPY requirements.txt /app/` кладе файл у **інший** `/app`, а `RUN pip
install -r requirements.txt` шукає його в робочій `"/ app"`:

```
ERROR: Could not open requirements file: [Errno 2] No such file or directory: 'requirements.txt'
Dockerfile:7
>>> RUN pip install --no-cache-dir -r requirements.txt
```

Ліки: `WORKDIR /app` — без пробілів.

**Важно — `PYTHONBUFFERED` замість `PYTHONUNBUFFERED`.** Такої змінної
Python не знає — вона нічого не вмикає, і помилки теж немає. Перевірено
(`print`, потім `sleep 5`, `docker logs` через 2 с):

| Змінна | `docker logs` |
|---|---|
| `PYTHONBUFFERED=1` | `[]` — порожньо, `print` застряг у буфері |
| `PYTHONUNBUFFERED=1` | `[hello from print]` |

Повідомлення самого `runserver` видно і з помилкою (Django пише їх у
stderr, а він не буферизується), тому на уроці опечатки не помітно —
зникнуть лише ваші `print()`.

### 13.3. Після виправлення

```dockerfile
ENV PYTHONUNBUFFERED=1
WORKDIR /app
```

```powershell
cd "d:\PY\Урок 18\практика\tech_store"
docker build -t tech-store .
docker run -d --name tech-store -p 8020:8000 tech-store
```

Порт ліворуч — **8020**, бо 8000 на цій машині зайнятий
(`unified-server`); праворуч лишається 8000 — там слухає `runserver`
у контейнері.

| URL `localhost:8020` | Код |
|---|---|
| `/` | 200 (ракета Django, `DEBUG=True`) |
| `/admin/` | 302 |

### 13.4. Чим відрізняється від нашого `ministore` (розділ 5)

| | `tech_store` викладача | наш `ministore` |
|---|---|---|
| база образу | `python:3.12` (повний) | `python:3.12-slim` |
| розмір образу | **1.68 ГБ** | 274 МБ |
| сервер | `runserver` (для розробки) | gunicorn |
| `.dockerignore` | **немає** → в образ їде все, навіть `Dockerfile`; у викладача ще й `.venv` (Windows-оточення, в Linux не працює) і `db.sqlite3` | є |
| користувач | root | `appuser` |
| база даних | SQLite у контейнері — зникне з контейнером | PostgreSQL у томі |

Для першого знайомства його варіант нормальний — далі, мабуть, додасть
compose і PostgreSQL.
