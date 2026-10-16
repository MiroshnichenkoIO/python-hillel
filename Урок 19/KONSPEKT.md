# Урок 19 — Docker Compose: оркестрація та міграція на PostgreSQL

Конспект розібраного. Поповнюється по ходу заняття.

Усі цифри — з реальних прогонів 16 жовтня 2026 (Docker Desktop, WSL2).
Практика — `Урок 19/практика/`.

---

## 0. Повторення уроку 18 — Docker: контейнеризація Python-додатків

### 0.1. Навіщо Docker

Оточення (Python, бібліотеки, системні пакети, налаштування) описується
**файлом** і приїжджає разом із кодом. «А в мене працює» зникає: той
самий скрипт на Windows показав Python 3.12.9, у контейнері
`python:3.12-slim` — Linux і Python 3.12.14.

Контейнер — **не** віртуальна машина: ядро спільне з хостом, тому
старт за секунди, а не хвилини.

### 0.2. Три слова

| Поняття | Що це | Як у 1С |
|---|---|---|
| **образ** | незмінний «зліпок»: ОС + Python + код | дистрибутив платформи + `.cf` |
| **контейнер** | запущений екземпляр образу, їх може бути багато | розгорнута база, що працює |
| **том** | папка поза контейнером, переживає його видалення | каталог бази / SQL-сервер |

### 0.3. Dockerfile — інструкція збирання

```dockerfile
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "ministore.wsgi:application", "--bind", "0.0.0.0:8000"]
```

- `RUN` — під час **збирання** (раз), `CMD` — під час **запуску** (щоразу);
- `requirements.txt` копіюють **до** `COPY . .` — тоді шар з `pip
  install` береться з кешу: 1 с замість 14 с;
- `entrypoint.sh`: `migrate` + `collectstatic` + `exec "$@"` (`exec` —
  щоб gunicorn став головним процесом і отримував сигнали зупинки);
- `.dockerignore` — що **не** їде в образ: `.venv`, `db.sqlite3`, `.env`.

### 0.4. Django в контейнері

| Правило | Чому |
|---|---|
| слухати `0.0.0.0:8000`, не `127.0.0.1` | інакше з хоста — тиша (`000`) |
| gunicorn, не `runserver` | `runserver` — лише для розробки |
| whitenoise | статика при `DEBUG=False` |
| налаштування з `os.environ` | один образ — різні `.env` |
| `DEBUG = os.environ.get(...) == '1'` | `bool('0')` — це `True` |
| `entrypoint.sh` з LF | CRLF → `no such file or directory`, хоча файл є |

### 0.5. Compose — сайт + база однією командою

```yaml
services:
  db:
    image: postgres:16
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck: { test: ["CMD-SHELL", "pg_isready ..."] }
  web:
    build: .
    ports: ["8018:8000"]
    depends_on: { db: { condition: service_healthy } }
volumes:
  pgdata:
```

- ім'я сервісу = ім'я в мережі → `POSTGRES_HOST=db` (з `localhost` —
  `Connection refused`, бо `localhost` у `web` — це сам `web`);
- `healthcheck` + `service_healthy` — `web` чекає, доки Postgres
  **готовий**, а не просто запущений;
- `down` → дані живі, `down -v` → том видалено, 0 товарів;
- змінили код → `up -d --build` (код **вшитий** в образ).

### 0.6. `tech_store` викладача

`startproject` + `Dockerfile` на повному `python:3.12` (**1.68 ГБ**
проти 274 МБ у slim), `runserver 0.0.0.0:8000`, без `.dockerignore`, база
— SQLite **всередині** контейнера. Дві помилки, перевірені збіркою:
`WORKDIR / app` (папка `"/ app"` → `requirements.txt` не знайдено) і
`PYTHONBUFFERED` (такої змінної немає — `print` не доходить до
`docker logs`). У нас — контейнер `tech-store` на порту **8020**.

### 0.7. Питання для самоперевірки

1. Образ чи контейнер — що з них «збирають», а що «запускають»? Скільки
   контейнерів можна запустити з одного образу?
2. Що станеться з часом збирання, якщо `COPY . .` поставити перед
   `pip install`? Чому?
3. Чому у файлі `.env` є паролі, а в `.env.example` — ні, і який з них
   комітять у git?
4. У контейнері `web` написано `POSTGRES_HOST=localhost`. Яку помилку
   отримаємо і чому?
5. Чим `depends_on: [db]` відрізняється від `depends_on` з
   `condition: service_healthy`?
6. Що переживе `docker compose down`, а що — `docker compose down -v`?
7. Поміняли `views.py`, зробили `docker compose restart web` — на сайті
   старе. Чому і що треба було зробити?

### 0.8. Місток до уроку 19 — дані, що зникають

У `tech_store` база — файл `/app/db.sqlite3` **у шарі контейнера**.
Перевірено 16 жовтня 2026:

```
docker exec tech-store python manage.py migrate
docker exec tech-store python manage.py createsuperuser ...  → Superuser created
User.objects.count()                                         → 1

docker rm -f tech-store
docker run -d --name tech-store -p 8020:8000 tech-store

User.objects.count()
django.db.utils.OperationalError: no such table: auth_user
```

Новий контейнер стартує з **образу**, а в образі бази немає — таблиць
теж немає, користувач зник. А `ministore` з уроку 18 (PostgreSQL у томі
`pgdata`) три дні працює, і після `down`/`up` там та сама сотня:

```
docker exec ministore-web-1 python manage.py shell -c "..."
postgresql 100
```

| | `tech_store` | `ministore` |
|---|---|---|
| база | SQLite, файл у контейнері | PostgreSQL, окремий сервіс |
| дані після перестворення контейнера | **зникли** | на місці (том) |
| драйвер у образі | немає: `import psycopg` → `ModuleNotFoundError` | `psycopg[binary]` у `requirements.txt` |
| скільки контейнерів | один | два: `web` + `db` |
| хто їх запускає | `docker run` з прапорцями руками | `docker compose up` |

Цим і займається урок 19:

- **оркестрація** — кілька сервісів одним файлом: хто з ким у мережі, хто
  кого чекає, що перезапускати;
- **міграція на PostgreSQL** — замінити SQLite на сервіс `db`: драйвер
  `psycopg`, `DATABASES` з оточення, том для даних, і **перенести дані**,
  якщо вони вже накопичились у SQLite (`dumpdata` / `loaddata`).

---

## 1. За викладачем: `docker-demo-app` — FastAPI + PostgreSQL у compose

Викладач відкрив **новий** проєкт `docker-demo-app` (PyCharm, Python
3.11) — уже не Django, а FastAPI. Повторено в
`Урок 19/практика/docker-demo-app`. На екрані був лише
`docker-compose.yml`; `Dockerfile`, `main.py` і `requirements.txt`
**угадані** мінімально (FastAPI + uvicorn + psycopg, ендпоінти `/` і
`/db`).

### 1.1. `docker-compose.yml` викладача

```yaml
version: '3.8'

services:
  web:
    build: .
    container_name: fastapi_web
    restart: always
    ports:
      - "8000:8000"          # у нас 8021:8000 — 8000 зайнятий
    environment:
      - ENVIRONMENT=production
    depends_on:
      - db
    networks:
      - app-net

  db:
    image: postgres:15-alpine
    container_name: postgres_db
    restart: always
    environment:
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD: secret_password
      POSTGRES_DB: app_db
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - app-net

volumes:
  pgdata:

networks:          # на екрані обрізано — але без цього не запуститься (1.3)
  app-net:
```

### 1.2. Що нового порівняно з `ministore` (урок 18)

| Ключ | Що робить |
|---|---|
| `container_name: fastapi_web` | фіксоване ім'я замість `docker-demo-app-web-1`. Мінус: два однакові проєкти на одній машині вже не запустити — ім'я зайняте |
| `restart: always` | Docker сам піднімає контейнер, якщо той упав, і після перезапуску Docker Desktop |
| `environment:` | змінні прямо в YAML. Два записи рівнозначні: список `- KEY=value` (у `web`) і словник `KEY: value` (у `db`) |
| `ports: "5432:5432"` у `db` | база видна **з Windows** на `localhost:5432` — можна підключити pgAdmin / DBeaver / PyCharm Database. Для `web` цей порт не потрібен — він ходить усередині мережі |
| `postgres:15-alpine` | Postgres на Alpine Linux (musl) — менший за Debian-варіант |
| `networks: [app-net]` | своя мережа замість автоматичної `<проєкт>_default` |

Результат прогону:

```
Network docker-demo-app_app-net  Created
Volume  docker-demo-app_pgdata   Created
Container postgres_db  Started
Container fastapi_web  Started

GET /    → {"message":"Hello from Docker","environment":"production"}
GET /db  → {"database":"PostgreSQL 15.19 on x86_64-pc-linux-musl,
            compiled by gcc (Alpine 15.2.0) ..."}
```

`environment` → `production` — змінна з YAML дійшла до Python через
`os.getenv("ENVIRONMENT")`. `musl` і `Alpine` у версії — це той самий
`15-alpine`.

### 1.3. Що перевірено живим прогоном

**`version: '3.8'` — застаріло.** Compose v2+ одразу пише:

```
the attribute `version` is obsolete, it will be ignored,
please remove it to avoid potential confusion
```

Нічого не ламає, але й нічого не робить — рядок можна видалити.
Старі підручники пишуть його за звичкою з часів `docker-compose` v1.

**`networks:` унизу файлу обов'язковий.** Якщо сервіс посилається на
`app-net`, а внизу немає оголошення:

```
service "web" refers to undefined network app-net: invalid compose project
```

А чи потрібна своя мережа взагалі? Compose і так створює одну спільну
мережу на проєкт, де `web` бачить `db` за ім'ям. `app-net` корисна,
коли сервісів багато і треба **розділити**: наприклад, `db` у мережі
`backend`, а `nginx` — лише у `frontend`, щоб він до бази не дістав.

**`depends_on: - db` без healthcheck — чекає запуску, а не
готовності.** Свіжий старт (`down -v` → `up -d`), `/db` кожні 0,3 с:

| Час | `/db` |
|---|---|
| 0,0 с | 000 — uvicorn ще не слухає |
| 0,4 с | 000 |
| 0,7 с | **500** — `web` уже працює, Postgres ще ні |
| 1,0 с | **500** |
| 1,3 с | 200 |

У журналі `web`:

```
psycopg.OperationalError: connection failed: connection to server at
"172.22.0.2", port 5432 failed: Connection refused
```

Тут це лише кілька 500, бо наш `main.py` підключається на **кожен
запит**. Якби застосунок підключався **на старті** (як Django з
`migrate` в `entrypoint.sh`), він би впав — а `restart: always` тихо
перезапускав би його, доки база не прокинеться. Працює, але маскує
проблему. Чесне рішення — як у `ministore`: `healthcheck` у `db` +
`condition: service_healthy`.

**`web` не знає, куди підключатися.** У `environment` веба лише
`ENVIRONMENT=production`, адреси бази немає. Тож у викладача вона,
мабуть, **вшита в код**. У нас — так само: `main.py` бере
`DATABASE_URL` з оточення, а за замовчуванням —
`postgresql://app_user:secret_password@db:5432/app_db`. Хост — `db`
(ім'я сервісу), не `localhost` (розділ 0.5).

**Паролі прямо в YAML.** `docker-compose.yml` комітять у git — разом з
`secret_password`. Як в уроці 18: `env_file: .env` + `.env` у
`.gitignore`.

### 1.4. Розміри

| Образ | Розмір |
|---|---|
| наш `docker-demo-app-web` (`python:3.11-slim`) | 239 МБ |
| `my-fasta…` / `docker-d…` у Docker Desktop викладача | 717 МБ |
| `postgres:15-alpine` у викладача | 416,7 МБ |

Який `FROM` у його `Dockerfile` — на екрані не видно; 717 МБ схоже на
не-slim образ.

### 1.4a. Що таке `environment`

**Змінні оточення** (environment variables) — пари `ІМ'Я=значення`, які
операційна система дає процесу при запуску. Програма читає їх, але в
коді їх немає. `environment:` у compose — список таких змінних, які
Docker покладе **в контейнер** перед стартом.

```yaml
web:
  environment:
    - ENVIRONMENT=production      # список
db:
  environment:
    POSTGRES_USER: app_user       # словник — те саме
```

Перевірено:

```
docker exec fastapi_web python -c "import os; print(os.getenv('ENVIRONMENT'))"
'production'

python на Windows (.venv):  os.getenv('ENVIRONMENT')  → None
docker exec postgres_db env | grep ^POSTGRES_
POSTGRES_PASSWORD=secret_password
POSTGRES_USER=app_user
POSTGRES_DB=app_db
```

Змінна існує **лише в контейнері**, для якого її задали. На Windows її
немає, у `web` немає `POSTGRES_*`, у `db` немає `ENVIRONMENT`.

**Хто їх читає:**

| Змінна | Хто читає | Що робить |
|---|---|---|
| `ENVIRONMENT` | **наш** код (`os.getenv`) | Docker і FastAPI про неї не знають — це просто мітка, сенс їй дає програміст (`if ENVIRONMENT == "production": …`) |
| `POSTGRES_USER` / `_PASSWORD` / `_DB` | скрипт образу `postgres` | при **першому** старті створює користувача, пароль і базу |
| `PYTHONUNBUFFERED` (урок 18) | сам Python | вимикає буфер `print` |

**Навіщо:** один образ — різна поведінка. Той самий `web` з
`ENVIRONMENT=development` на ноутбуці і `production` на сервері, без
перезбирання. У Django уроку 18 так передавали `DJANGO_DEBUG`,
`POSTGRES_HOST`, `DJANGO_SECRET_KEY`.

**Як у 1С:** параметри запуску `/C` (`ПараметрЗапуска`) або
«Администрирование → Параметры» — значення дає той, хто **запускає**, а
конфігурація лише читає. Код однаковий, налаштування різні.

**Пастка — `POSTGRES_*` працюють лише один раз.** Скрипт образу створює
користувача тільки в **порожньому** томі. Перевірено: той самий том
`pgdata`, запуск з `POSTGRES_PASSWORD=new_password`:

```
PostgreSQL Database directory appears to contain a database; Skipping initialization

new_password    → FATAL: password authentication failed for user "app_user"
secret_password → OK
```

Пароль у YAML поміняли, а в базі лишився старий. Ліки: змінити пароль
SQL-ом (`ALTER USER app_user PASSWORD '…'`) або, якщо даних не шкода,
`docker compose down -v`.

Чому перевіряли з **іншого** контейнера: усередині `db` з `127.0.0.1`
пускає без пароля взагалі (`pg_hba.conf`: `host all all 127.0.0.1/32
trust`), там підходив будь-який пароль. Пароль перевіряється лише для
підключень по мережі (`host all all all scram-sha-256`) — як у `web`.

**`environment` проти `env_file`:** перше — значення прямо в YAML (і в
git), друге — `env_file: .env`, значення в окремому файлі, який у git
не кладуть. Усередині контейнера результат однаковий.

### 1.4b. Що таке `networks`

Ключ зустрічається **двічі**, і це різні речі:

```yaml
services:
  db:
    networks:        # 1) «підключи цей сервіс до мережі app-net»
      - app-net

networks:            # 2) «створи мережу app-net» (оголошення)
  app-net:
```

Як змінна в Python: внизу її **оголошують**, у сервісі —
**використовують**. Без оголошення — `service "web" refers to undefined
network app-net` (розділ 1.3).

**Що таке мережа Docker:** віртуальний «комутатор» на хості. Кожен
підключений контейнер отримує свою IP-адресу, і контейнери однієї
мережі бачать один одного. Перевірено:

```
docker network inspect docker-demo-app_app-net
172.22.0.0/16 | fastapi_web=172.22.0.3  postgres_db=172.22.0.2
```

- ім'я мережі compose префіксує назвою проєкту (папки):
  `app-net` → `docker-demo-app_app-net`;
- драйвер `bridge` — звичайна мережа на одному хості.

**Вбудований DNS — головне, навіщо мережа.** У мережі ім'я сервісу
перетворюється на IP:

```
docker exec fastapi_web getent hosts db postgres_db
172.22.0.2      db
172.22.0.2      postgres_db       # container_name теж працює
```

Тому в `DATABASE_URL` — `@db:5432`, а не IP: IP при перестворенні
може змінитись, ім'я — ні.

**Ізоляція — перевірено:**

| Звідки шукаємо `db` | Результат |
|---|---|
| `fastapi_web` (у `app-net`) | `172.22.0.2` |
| новий контейнер **без** мережі | нічого, код виходу 2 — не знайдено |
| новий контейнер з `--network docker-demo-app_app-net` | `172.22.0.2` |
| `ministore-web-1` (проєкт уроку 18) | `172.21.0.2` — **інший** Postgres |

Останній рядок важливий: в обох проєктах сервіс зветься `db`, але
конфлікту немає — кожен проєкт у своїй мережі, і `db` там свій. Як дві
бази 1С з довідником «Номенклатура»: імена однакові, дані різні.

**Чи потрібна `app-net` у цьому проєкті?** Ні: без ключа `networks`
compose сам створює мережу `docker-demo-app_default` і кладе туди всі
сервіси — так працював `ministore` (урок 18). Своя мережа потрібна,
коли треба **розділити** сервіси:

```yaml
services:
  nginx:    { networks: [frontend] }
  web:      { networks: [frontend, backend] }   # міст між ними
  db:       { networks: [backend] }             # nginx до бази не дістане
networks:
  frontend:
  backend:
```

**`driver: bridge` — як у викладача:**

```yaml
networks:
  app-net:
    driver: bridge
```

`bridge` — драйвер за замовчуванням, рядок нічого не змінює:
`ministore_default` без нього теж `bridge`. Інші драйвери: `host`
(контейнер прямо в мережі хоста, без ізоляції), `none` (без мережі),
`overlay` (кілька машин, Docker Swarm).

**Пастка — перевірено.** Дописали `driver: bridge` у **працюючий** стек
і зробили `docker compose up -d`. Compose вирішив, що мережа змінилась:

```
Container fastapi_web Stopped
Container postgres_db Stopped
Network docker-demo-app_app-net Removed
Network docker-demo-app_app-net Created
Container postgres_db Started
Container fastapi_web Started
```

Контейнери **не перестворені**, а лише перепідключені до нової мережі
— і втратили псевдонім сервісу:

```
docker inspect postgres_db  → dns=[postgres_db f849a2dc7941]     # db зник
/db → 500: failed to resolve host 'db': No address associated with hostname
```

`postgres_db` (container_name) знаходиться, `db` (ім'я сервісу) — ні.
Ліки:

```
docker compose up -d --force-recreate
dns=[postgres_db db 45905d4f1f64]  →  /db 200
```

Правило: змінили щось у `networks:` — `up -d --force-recreate` (або
`down` + `up -d`; том при цьому лишається).

**`networks` проти `ports`:**

| | Хто бачить |
|---|---|
| `networks` | лише контейнери тієї ж мережі, за іменем сервісу |
| `ports: "5432:5432"` | Windows (`localhost:5432`): pgAdmin, DBeaver, браузер |

`web` ходить до `db` через **мережу**, `ports` для цього не потрібен.

### 1.4c. Запуск у викладача: `docker compose up`

```
#12 naming to docker.io/library/docker-demo-app-web:latest
[+] up 3/3
 ✔ Image docker-demo-app-web  Built
 ✔ Container fastapi_web      Started
 ✔ Container postgres_db      Started
```

- образ названо **`<проєкт>-<сервіс>`**: папка `docker-demo-app` +
  сервіс `web` → `docker-demo-app-web`. У Docker Desktop обрізано до
  `docker-d…`. Старий `my-fasta…` (зібраний раніше вручну `docker
  build -t …`) compose не використовує — він просто займає місце;
- `test_main.http` у проєкті — файл HTTP-клієнта PyCharm: запити
  пишуться текстом, кнопка ▶ біля рядка надсилає. У нас — такий самий
  на 8021 (`/` і `/db`), розділювач запитів `###`.

**`.venv` усередині проєкту без `.dockerignore`.** У дереві викладача
`.venv` лежить у папці проєкту, а `.dockerignore` немає — `COPY . .`
везе Windows-venv в образ. Перевірено на копії нашого проєкту з
`.venv` (fastapi + uvicorn + psycopg, 43,5 МБ на диску):

| | Розмір образу |
|---|---|
| з `.dockerignore` | 239 МБ |
| без `.dockerignore`, `.venv` поряд | **306 МБ** (`/app/.venv` — 51 МБ) |

У контейнері цей venv **марний**: там `Scripts\*.exe` і Windows-шляхи,
а пакети Python бере з `pip install` у шарі нижче. Плюс кожна зміна у
`.venv` ламає кеш шару `COPY . .`. Ліки — `.dockerignore` з `.venv`
(урок 18, розділ 6).

717 МБ у викладача лише venv-ом не пояснити (+67 МБ) — швидше за все,
у `FROM` у нього не `-slim`. `Dockerfile` на екрані ще не відкривали.

### 1.4d. Екран студента (Serhii) — що видно і що перевірено

У журналі збирання його `Dockerfile` (той самий, що у викладача):

```
[1/6] FROM python:3.11-slim
[2/6] WORKDIR /app
[3/6] RUN apt-get update && apt-get install -y --no-install-recommends
      build-essential && rm -rf /var/lib/apt/lists/*
[4/6] COPY requirements.txt .
[5/6] RUN pip install --no-cache-dir -r requirements.txt
[6/6] COPY . .
naming to docker.io/library/my-fastapi-app:latest
```

**`build-essential` — звідки 717 МБ.** Це компілятор `gcc` + `make` +
заголовки — потрібні лише тоді, коли пакет збирається з вихідних кодів
(наприклад, `psycopg2` без `-binary`). Перевірено на нашому проєкті:

| | Розмір | `gcc --version` |
|---|---|---|
| `python:3.11-slim`, без `build-essential` | 239 МБ | `gcc: not found` |
| те саме + `build-essential` | **684 МБ** | `gcc (Debian 14.2.0-19)` |

+445 МБ, а наші пакети (`psycopg[binary]`, fastapi, uvicorn) ставляться
готовими «колесами» (wheel) і компілятора не потребують. Якщо компілятор
таки потрібен — збирають у двох стадіях (multi-stage build): `gcc` у
першому образі, у фінальний копіюють лише результат.

**`docker build -t my-fastapi-app .` — не те саме, що compose.** Образ
зібрано, але **контейнерів немає**. Compose будує свій образ
`<проєкт>-web` і на `my-fastapi-app` не дивиться (хіба що в сервісі
написати `image: my-fastapi-app`). Запуск стека — лише
`docker compose up -d --build`.

**Ім'я тому має збігатися.** Якщо в сервісі `pgdata:/var/lib/…`, а
внизу оголошено інше ім'я:

```
service "db" refers to undefined volume pgdata: invalid compose project
```

Як з `networks` (1.4b): оголошення внизу й використання в сервісі —
одне й те саме ім'я.

### 1.4e. FastAPI + база — що потрібно

До цього `main.py` лише питав у бази версію. Щоб **працювати з
даними**, потрібні ті самі частини, що в уроці 9 (SQLAlchemy 2 +
FastAPI), тільки база тепер — сервіс `db` у compose. Зроблено в
`docker-demo-app`, усе прогнано.

**Що потрібно — по шарах:**

| Що | Файл | Навіщо | Урок |
|---|---|---|---|
| драйвер `psycopg[binary]` | `requirements.txt` | Python ↔ PostgreSQL | 8–9 |
| `SQLAlchemy` | `requirements.txt` | ORM: класи замість SQL | 9 |
| URL бази + `engine` + `SessionLocal` + `Base` | `database.py` | де база і як відкривати сесію | 9 |
| `get_db()` з `yield` | `database.py` | сесія на **один запит**, закривається сама | 7, 9 |
| модель `Item` | `models.py` | таблиця в базі | 9 |
| схеми Pydantic `ItemCreate` / `ItemRead` | `schemas.py` | що приймаємо / що віддаємо (валідація, 422) | 7 |
| `create_all` у `lifespan` | `main.py` | створити таблиці при старті | 9 |
| ендпоінти з `Depends(get_db)` | `main.py` | CRUD | 7, 9 |

**1. URL — драйвер у назві схеми:**

```python
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://app_user:secret_password@db:5432/app_db",
)
```

`користувач:пароль` — з `POSTGRES_USER`/`POSTGRES_PASSWORD`, хост `db` —
ім'я сервісу, база — `POSTGRES_DB`. **Пастка, перевірено:** без
`+psycopg` SQLAlchemy бере старий драйвер `psycopg2`:

```
DATABASE_URL=postgresql://... → ModuleNotFoundError: No module named 'psycopg2'
```

(`psycopg.connect()` напряму, як у першій версії `main.py`, розуміє
`postgresql://` — це лише вимога SQLAlchemy.)

**2. `database.py`:**

```python
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

class Base(DeclarativeBase):
    """База моделей."""

def get_db() -> Iterator[Session]:
    """Сесія."""
    with SessionLocal() as session:
        yield session
```

`pool_pre_ping=True` — перед видачею з'єднання з пулу перевірити, чи
воно живе (після перезапуску контейнера `db` старі з'єднання мертві).

**3. Модель і схеми — два різні класи:**

```python
class Item(Base):                        # таблиця
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class ItemCreate(BaseModel):             # що приходить від клієнта
    name: str = Field(min_length=1, max_length=100)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

class ItemRead(ItemCreate):              # що віддаємо
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
```

`id` і `created_at` клієнт **не** надсилає — їх дає база. Тому
`ItemCreate` без них. `from_attributes=True` — дозволяє Pydantic
читати об'єкт SQLAlchemy (`item.name`), а не лише словник.

**4. Ендпоінти — сесія через `Depends`:**

```python
@app.post("/items", response_model=ItemRead, status_code=201)
def create_item(data: ItemCreate, db: Session = Depends(get_db)) -> Item:
    item = Item(**data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Name already exists")
    db.refresh(item)
    return item
```

`def`, а не `async def` — SQLAlchemy тут синхронний, FastAPI сам
виконає такий ендпоінт у потоці й не заблокує сервер.

**Прогін (`localhost:8021`):**

| Запит | Код | Відповідь |
|---|---|---|
| `POST /items` Ноутбук 25999.90 | 201 | `id: 1`, `created_at` від бази |
| `POST /items` Мишка 499 | 201 | `price: "499.00"` — `Numeric(10,2)` |
| `POST /items` Ноутбук ще раз | **409** | `UNIQUE` → `IntegrityError` |
| `POST /items` `name=""`, `price=-1` | **422** | дві помилки Pydantic, до бази не дійшло |
| `GET /items` | 200 | список |
| `DELETE /items/2` | 204 | |
| `GET /items/2` | 404 | `Item not found` |

Таблиця, яку створив `create_all`, — з `psql` у контейнері `db`:

```
docker exec postgres_db psql -U app_user -d app_db -c "\d items"
 id         | integer                | not null | nextval('items_id_seq'::regclass)
 name       | character varying(100) | not null |
 price      | numeric(10,2)          | not null |
 created_at | timestamp without time zone | not null | now()
    "items_name_key" UNIQUE CONSTRAINT, btree (name)
```

**5. Пастка — `create_all` на старті і `depends_on` без healthcheck.**
Холодний старт (`down -v` → `up -d`):

```
fastapi_web | psycopg.OperationalError: ... port 5432 failed: Connection refused
fastapi_web | ERROR:    Application startup failed. Exiting.
fastapi_web | INFO:     Started server process [1]
fastapi_web | INFO:     Application startup complete.
RestartCount=1
```

Тепер застосунок ходить у базу **на старті** — і падає, бо Postgres ще
ініціалізується (розділ 1.3 передбачав саме це). Врятував
`restart: always`: Docker перезапустив `web`, і вдруге база вже була
готова. Працює, але це «пощастило», а не порядок запуску. Чесно —
`healthcheck` у `db` + `condition: service_healthy` (як у `ministore`).

**6. `create_all` не змінює таблиці.** Додали поле в модель — у
існуючій таблиці колонки не з'явиться (урок 9). Для змін схеми —
Alembic, як у `bookshop` уроку 9.

**Перевірити руками:** `http://localhost:8021/docs` — Swagger, усі
ендпоінти з кнопкою «Try it out»; або `test_main.http` (тепер з
`POST`/`GET`/`DELETE`).

### 1.4f. За викладачем: `database.py` і `docker run`

**Екран викладача:**

```python
import os
import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DB_USER = os.getenv('DB_USER', "app_user")
DB_PASSWORD = os.getenv('DB_PASSWORD', "secret_password")
DB_HOST = os.getenv('DB_HOST', "db")
DB_PORT = os.getenv('DB_PORT', "5432")
DB_NAME = os.getenv('DB_NAME', "app_db")
```

`requirements.txt` викладача (з жовтої смуги PyCharm):
`fastapi==0.110.0`, `uvicorn==0.28.0`, `psycopg2-binary==2.9.9`.

**Що тут відбувається.** Кожна частина адреси бази — окрема змінна
оточення з **значенням за замовчуванням** (другий аргумент `getenv`).
У `docker-compose.yml` ці змінні не задані, тож беруться значення за
замовчуванням — вони збігаються з `POSTGRES_*` сервісу `db`. Далі з них
збирають URL:

```python
DATABASE_URL = (
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)
```

З `psycopg2` схема `postgresql://` **правильна** — це драйвер
SQLAlchemy за замовчуванням (на відміну від `psycopg` 3, розділ 1.4e).
Перевірено: `engine.dialect.driver` → `psycopg2`.

**Перевірено — що з цим не так:**

| На екрані | Що буде | Перевірка |
|---|---|---|
| `import sqlalchemy`, а в `requirements.txt` його **немає** | контейнер не стартує | образ з його `requirements.txt`: `ModuleNotFoundError: No module named 'sqlalchemy'` |
| `from sqlalchemy.ext.declarative import declarative_base` | працює, але застаріло з 2.0 | `MovedIn20Warning: The declarative_base() function is now available as sqlalchemy.orm.declarative_base()` |
| жовта смуга «Package requirements … are not satisfied» | це про **локальний** `.venv` PyCharm, не про контейнер | у контейнер пакети ставить `pip install` з `Dockerfile` |

Червоні підкреслення `sqlalchemy` у PyCharm — та сама причина: у
локальному `.venv` бібліотеки немає. На контейнер це не впливає, але
підказки й автодоповнення не працюють. Ліки: `pip install -r
requirements.txt` у `.venv` (і додати `SQLAlchemy` в `requirements.txt`).

Сучасний запис замість `ext.declarative`:

```python
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    """База моделей."""
```

**`docker run` у терміналі викладача:**

```
docker run -d --name demo-container -p 8000:8000 my-fastapi-app:latest
docker: Error response from daemon: Conflict. The container name
"/demo-container" is already in use by container "f004131f…".
You have to remove (or rename) that container to be able to reuse that name.
```

Відтворено. `--name` — **унікальний**: контейнер з цим ім'ям уже є (з
минулого запуску; зупинений контейнер теж займає ім'я). Ліки:

```powershell
docker rm -f demo-container      # видалити старий (-f — навіть якщо працює)
docker run -d --name demo-container -p 8000:8000 my-fastapi-app:latest
```

Але навіть після цього — дві проблеми, обидві перевірені:

- **порт.** Якщо compose-стек запущено, `fastapi_web` уже тримає 8000
  на хості: `Bind for 0.0.0.0:8000 failed: port is already allocated`
  (у нас відтворено на 8021);
- **мережа.** `docker run` без `--network` кладе контейнер у
  стандартну мережу `bridge`, а не в `app-net`. Ім'я `db` там не
  існує: `socket.gaierror: [Errno -2] Name or service not known`.

Тобто `docker run` окремого образу і compose — два різні шляхи. Коли є
`docker-compose.yml`, запускати через `docker compose up -d --build`.

**У нас** `database.py` переписано під викладача (змінні `DB_*`, URL
через f-string, `psycopg2-binary`, версії fastapi/uvicorn як у нього) +
`SQLAlchemy==2.0.52` у `requirements.txt` і `DeclarativeBase` замість
`ext.declarative`. Перезібрано: `POST /items` → 201, `GET /items` → 200,
драйвер `psycopg2`.

### 1.4g. `database.py` викладача — продовження

```python
SQLALCHEMY_DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class VisitLog(Base)        # набирає далі
```

| Рядок | Що робить |
|---|---|
| `create_engine(URL)` | «двигун»: знає адресу, тримає пул з'єднань. Сам у базу ще не ходить — перше з'єднання при першому запиті |
| `sessionmaker(...)` | **фабрика** сесій: `SessionLocal()` — нова сесія (одиниця роботи, урок 9) |
| `autocommit=False` | зміни йдуть у базу лише після `commit()` |
| `autoflush=False` | не надсилати `INSERT`/`UPDATE` автоматично перед кожним `SELECT` — лише при `commit()`/`flush()` |
| `Base = declarative_base()` | батьківський клас моделей; `Base.metadata` збирає всі таблиці для `create_all` |
| `class VisitLog(Base)` | модель — таблиця журналу відвідувань |

Цей шаблон — з офіційного туторіалу FastAPI «SQL Databases» часів
SQLAlchemy 1.4; звідти й `autocommit=False`, `ext.declarative`.

**Перевірено (SQLAlchemy 2.0.52):**

| На екрані | Результат |
|---|---|
| `from sqlalchemy import … DataTime` (рядок 3) | **`ImportError: cannot import name 'DataTime' from 'sqlalchemy'`** — правильно `DateTime`. Впаде ще на імпорті, до будь-чого іншого |
| `sessionmaker(autocommit=False, …)` | працює (`OK`). У 2.0 режиму autocommit уже немає: `False` — і так за замовчуванням, а `autocommit=True` → `ArgumentError: autocommit=True is no longer supported`. Рядок можна не писати |
| `class VisitLog(Base)` без `:` | `SyntaxError: expected ':'` — мабуть, ще набирає |
| `declarative_base` з `sqlalchemy.ext.declarative` | `MovedIn20Warning` (1.4f); той самий з `sqlalchemy.orm` — без попередження |

**У нас** `database.py` тепер з іменами викладача
(`SQLALCHEMY_DATABASE_URL`, `sessionmaker(autocommit=False,
autoflush=False, bind=engine)`, `Base = declarative_base()`), але
`declarative_base` імпортовано з `sqlalchemy.orm`. Модель `Item` і
`get_db` лишились. Перезібрано: `POST /items` → 201, `GET /items` →
200 (дві позиції — дані в томі пережили перезбирання образу).

### 1.4h. Модель `VisitLog` і `init_db()`

```python
class VisitLog(Base):
    __tablename__ = "visit_logs"

    id = Column(Integer, primary_key=True, index=True)
    client_ip = Column(String, nullable=True)
    visited_at = Column(DateTime, default=datetime.datetime.utcnow)


def init_db():
    Base.metadata.create_all(bind=engine)
```

Це **старий стиль** SQLAlchemy (`Column(...)` без `Mapped[...]`) —
працює і в 2.0. Наш `Item` — новий стиль (`Mapped` +
`mapped_column`). Обидва живуть на одному `Base`.

| Рядок | Що робить |
|---|---|
| `__tablename__` | ім'я таблиці в базі |
| `primary_key=True` | первинний ключ; у PostgreSQL — `SERIAL` (`nextval('visit_logs_id_seq')`) |
| `client_ip = Column(String, nullable=True)` | IP відвідувача, може бути порожнім. `String` без довжини → `VARCHAR` без обмеження (у PostgreSQL можна; у MySQL — помилка) |
| `default=datetime.datetime.utcnow` | значення ставить **Python** при `INSERT`, якщо поле не передали |
| `init_db()` | `CREATE TABLE` для всіх моделей, яких ще немає (наявні **не змінює**, урок 9) |

Таблиця після `init_db()` (у нас викликається з `lifespan` у `main.py`):

```
 id         | integer                     | not null | nextval('visit_logs_id_seq'::regclass)
 client_ip  | character varying           |          |
 visited_at | timestamp without time zone |          |
Indexes:
    "visit_logs_pkey" PRIMARY KEY, btree (id)
    "ix_visit_logs_id" btree (id)
```

**Перевірено:**

**`index=True` на первинному ключі — зайвий індекс.** PK уже має
індекс `visit_logs_pkey`; `index=True` створив **другий** `ix_visit_logs_id`
на ту саму колонку. Кожен `INSERT` оновлює обидва. Звідки звичка —
туторіал FastAPI. Для PK `index=True` не пишуть.

**`default=` у бази не видно.** У колонці `visited_at` стовпчик
`Default` **порожній** — значення підставляє SQLAlchemy, а не
PostgreSQL. Вставка через `psql` чи pgAdmin дасть `NULL`. Якщо треба,
щоб ставила база, — `server_default=func.now()` (як у нашого `Item`:
там у `\d items` видно `now()`).

**`utcnow` без дужок — правильно.** Передається **функція**, і
SQLAlchemy викликає її на кожен `INSERT`. З дужками функцію викликано
**один раз** при імпорті модуля — і всі рядки отримують той самий час:

| Запис | Два `INSERT` з паузою 1,2 с |
|---|---|
| `default=datetime.datetime.utcnow` | `17:44:25`, `17:44:26` — різний |
| `default=datetime.datetime.utcnow()` | `17:44:26`, `17:44:26` — **застиг** |

**Чому `utcnow` закреслено в PyCharm.** З Python 3.12 застаріло:

| Python | `datetime.datetime.utcnow()` з `-W always` |
|---|---|
| 3.11.17 (наш контейнер, як у викладача) | без попередження |
| 3.12 (`python:3.12-slim`) | `DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).` |

PyCharm закреслює за довідником стандартної бібліотеки, навіть якщо
інтерпретатор 3.11. Ще одна причина: `utcnow()` повертає час **без
часового поясу** (`tzinfo: None`) — о 20:44 за Києвом у базі
`17:44:25`, і з самого значення не зрозуміло, що це UTC. Сучасно:

```python
visited_at = Column(DateTime(timezone=True),
                    default=lambda: datetime.datetime.now(datetime.UTC))
# або нехай час ставить база:
visited_at = Column(DateTime(timezone=True), server_default=func.now())
```

`lambda` — бо знову потрібна **функція**, а не значення. Сам PostgreSQL
у контейнері живе в UTC: `select now()` → `17:44:26+00:00`.

### 1.4i. `main.py` викладача: старт і сесія

```python
from fastapi import FastAPI, Request, Depends
from sqlalchemy.orm import Session
from database import SessionLocal, init_db
import os

app = FastAPI()

@app.on_event("startup")
def startup_event():
    init_db()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def read_root(request: Request, db: Session = Depends(get_db)):
    ...                                   # тут буде запис візиту
    return {
        "message": "Hello from Dockerized FastAPI!",
        "environment": os.getenv("ENVIRONMENT", "development")
    }
```

**`@app.on_event("startup")`** — функція виконується **один раз**, коли
сервер стартує, до першого запиту. Тут — створити таблиці. PyCharm
закреслює, бо застаріло; перевірено у FastAPI 0.110.0:

```
DeprecationWarning:
        on_event is deprecated, use lifespan event handlers instead.
```

Заміна — `lifespan` (у нас з розділу 1.4e):

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()          # до yield — на старті
    yield
                       # після yield — на зупинці (закрити пули тощо)

app = FastAPI(lifespan=lifespan)
```

Пастка 1.4e тут та сама: `init_db()` на старті йде в базу, і при
холодному старті без healthcheck `web` падає, рятує `restart: always`.

**`get_db()` з `try/finally`** — залежність FastAPI (`Depends`, урок
7). До `yield` — відкрити сесію, `yield db` — віддати її ендпоінту,
після відповіді FastAPI повертається у функцію і виконує `finally` —
`db.close()` **навіть якщо ендпоінт впав**. З'єднання повертається в
пул. Наш колишній варіант `with SessionLocal() as session: yield
session` — те саме, `with` сам закриває.

Без `close()` кожен запит забирав би з'єднання з пулу назавжди: пул
SQLAlchemy — 5 + 10 з'єднань, далі запити **чекають** 30 с і падають з
`TimeoutError: QueuePool limit … reached`.

**`request: Request`** — сам об'єкт запиту (заголовки, IP, URL).
FastAPI підставляє його за **анотацією типу**, `Depends` не потрібен.

**Який IP буде в `request.client.host`.** Сам ендпоінт ще порожній, але
журнал uvicorn уже показує, звідки приходять запити:

```
fastapi_web | INFO: 172.22.0.1:54464 - "GET /items HTTP/1.1" 200 OK
docker network inspect … → gateway=172.22.0.1
```

`172.22.0.1` — **шлюз** мережі `app-net`, тобто сам Docker, що
пробрасує порт. Справжній IP користувача контейнер не бачить: з
Windows, з браузера, з `curl` — завжди `172.22.0.1`. На проді перед
застосунком стоїть nginx, який передає справжню адресу заголовком
`X-Forwarded-For`, і uvicorn запускають з `--proxy-headers`.

**У нас:** `get_db` перенесено з `database.py` у `main.py` у стилі
викладача (`try/finally`), `read_root(request, db)` — як у нього;
замість `on_event` лишили `lifespan`. Перезібрано: `/` → 200
`Hello from Dockerized FastAPI!`, `/items` → 200.

### 1.4j. Запис візиту — `read_root` повністю

```python
@app.get("/")
def read_root(request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    db_visit = VisitLog(client_ip=client_ip)
    db.add(db_visit)
    db.commit()
    db.refresh(db_visit)

    total_visits = db.query(VisitLog).count()

    return {
        "message": "Hello from Dockerized FastAPI with PostgreSQL!",
        "environment": os.getenv("ENVIRONMENT", "development"),
        "total_visits": total_visits,
        "your_ip": client_ip,
    }
```

| Рядок | Що робить |
|---|---|
| `request.client.host if request.client else "unknown"` | IP клієнта; `request.client` буває `None` (наприклад, у тестах) |
| `VisitLog(client_ip=…)` | новий об'єкт, у базі його ще немає (стан *transient*, урок 9) |
| `db.add()` | сесія взяла об'єкт під нагляд (*pending*) |
| `db.commit()` | `INSERT` + `COMMIT`; `visited_at` підставив `default=utcnow` |
| `db.refresh()` | перечитати рядок з бази (отримати `id`, `visited_at`). Тут **результат не використовується** — зайвий `SELECT` |
| `db.query(VisitLog).count()` | скільки всього записів |

`VisitLog` треба імпортувати в `main.py`: `from database import
SessionLocal, init_db, VisitLog` — інакше `NameError` на першому ж
запиті (а не на старті).

**Прогін:**

```
GET /  → "total_visits":1, "your_ip":"172.22.0.1"
GET /  → "total_visits":2, "your_ip":"172.22.0.1"
GET /  → "total_visits":3, "your_ip":"172.22.0.1"
з контейнера db: wget http://web:8000/
       → "total_visits":4, "your_ip":"172.22.0.2"
docker compose down → up -d
GET /  → "total_visits":5        # лічильник пережив перезапуск — том pgdata
```

- **IP** — як передбачено в 1.4i: з Windows завжди `172.22.0.1` (шлюз
  Docker). Справжню адресу контейнера видно лише зсередини мережі:
  запит із `postgres_db` дав його IP `172.22.0.2`;
- **лічильник після `down`/`up` — 5, а не 1.** Ось і різниця з
  `tech_store` (розділ 0.8): там SQLite у контейнері, і після
  перестворення таблиць не було взагалі.

**`db.query(...)` — старий стиль** (SQLAlchemy 1.x, у 2.0 — «legacy», але
працює). І `.count()` робить **підзапит**:

```sql
SELECT count(*) AS count_1
FROM (SELECT visit_logs.id, visit_logs.client_ip, visit_logs.visited_at
      FROM visit_logs) AS anon_1
```

Стиль 2.0 (урок 9) — пряміше:

```python
total_visits = db.scalar(select(func.count()).select_from(VisitLog))
# SELECT count(*) FROM visit_logs
```

На 5 рядках різниці немає; PostgreSQL зазвичай сам розгортає такий
підзапит.

### 1.4k. Змінні `DB_*` у compose і перезапуск

Викладач додав у `web`:

```yaml
    environment:
      - ENVIRONMENT=production
      - DB_USER=app_user
      - DB_PASSWORD=secret_password
      - DB_HOST=db
      - DB_PORT=5432
      - DB_NAME=app_db
```

Тепер `os.getenv('DB_USER', "app_user")` у `database.py` бере значення
**з compose**, а друге значення (за замовчуванням) — лише запасне, для
запуску без Docker. Перевірено:

```
docker exec fastapi_web sh -c 'env | grep ^DB_'
DB_HOST=db  DB_NAME=app_db  DB_PASSWORD=secret_password  DB_PORT=5432  DB_USER=app_user
GET / → "total_visits":6
```

**Чи треба перезбирати?** Ні. Змінні оточення — не частина образу, а
налаштування контейнера. `docker compose up -d` сам бачить, що
`environment` змінився, і **перестворює** контейнер:

```
Container fastapi_web Recreate
Container fastapi_web Started
```

Образ не збирався (немає `Built`), `db` не чіпали. `--build` потрібен,
коли змінився **код** або `Dockerfile`/`requirements.txt` (урок 18).

| Що змінили | Команда |
|---|---|
| `environment`, `ports`, `restart` у compose | `docker compose up -d` (Recreate) |
| `main.py`, `database.py`, `requirements.txt`, `Dockerfile` | `docker compose up -d --build` |
| `networks` | `docker compose up -d --force-recreate` (1.4b) |

**Пастка — пароль у двох місцях.** `DB_PASSWORD` у `web` і
`POSTGRES_PASSWORD` у `db` мусять збігатися, а їх пишуть руками двічі.
Перевірено з `DB_PASSWORD=wrong`:

```
psycopg2.OperationalError: connection to server at "db" (172.22.0.2),
port 5432 failed: FATAL: password authentication failed for user "app_user"
Status=restarting RestartCount=7          # за 15 секунд
GET / → 000
```

`init_db()` на старті падає → контейнер падає → `restart: always`
піднімає → знову падає. **Нескінченне коло**, а сайт мовчить. Тут
`restart: always` уже не рятує, як у 1.4e, а лише ховає помилку —
видно її тільки в `docker compose logs web`.

Ліки — значення один раз, у `.env`, і підстановка `${…}`:

```yaml
# .env (не в git)
POSTGRES_USER=app_user
POSTGRES_PASSWORD=secret_password
POSTGRES_DB=app_db
```

```yaml
  web:
    environment:
      - DB_USER=${POSTGRES_USER}
      - DB_PASSWORD=${POSTGRES_PASSWORD}
      - DB_NAME=${POSTGRES_DB}
  db:
    env_file: .env
```

**У викладача перед перезапуском:** після невдалого `docker run`
лишився контейнер `demo-container` з `-p 8000:8000`. Якщо він
працює — він тримає порт 8000, і `docker compose up` впаде з `Bind for
0.0.0.0:8000 failed: port is already allocated` (1.4f). Прибрати:
`docker rm -f demo-container`.

### 1.4l. У викладача `web` не стартує (порт 8080)

Викладач змінив порт на `"8080:8000"` і зробив `up --build`:
`Image Built`, `Network … Created`, `Volume … Created`, обидва
контейнери `Started`. Але в Docker Desktop `web` крутиться (spinner) —
`restart: always` перезапускає його по колу, а в журналі traceback:

```
File ".../uvicorn/server.py", line 69, in serve
    config.load()
File ".../uvicorn/config.py", line 433, in load
    self.loaded_app = import_from_string(self.app)
```

`import_from_string("main:app")` — uvicorn **імпортує `main.py`**. Отже,
помилка в коді ще **до** першого запиту, порт тут ні до чого. Справжня
причина — в **останньому** рядку traceback (читати знизу, урок 17),
який на екрані за межами вікна.

Що з його екранів падає саме на імпорті — обидва варіанти відтворено:

| Причина (бачили на екрані) | Останні рядки traceback |
|---|---|
| у `requirements.txt` немає `SQLAlchemy` (1.4f) | `from sqlalchemy import …` → `ModuleNotFoundError: No module named 'sqlalchemy'` |
| `DataTime` у `database.py` (1.4g) | `ImportError: cannot import name 'DataTime' from 'sqlalchemy'` |

Ліки: додати `SQLAlchemy==2.0.52` у `requirements.txt`, виправити на
`DateTime`, потім `docker compose up -d --build` (змінився код і
залежності — тільки з `--build`).

Як побачити останній рядок без прокрутки:

```powershell
docker compose logs web --tail 5
```

### 1.4m. Завдання: ендпоінт `/logs`

Умова: дістати з бази журнал `VisitLog` через SQLAlchemy і повернути
IP та дату візиту. Остаточна версія — **у стилі викладача** (весь
`main.py` переписано під нього: `on_event`, без анотацій результату,
наші `/db` і `/items` прибрано; `models.py`/`schemas.py` лишились у
папці, але не використовуються):

```python
@app.get("/logs")
def read_logs(db: Session = Depends(get_db)):
    logs = db.query(VisitLog).all()
    return [
        {
            "id": log.id,
            "client_ip": log.client_ip,
            "visited_at": log.visited_at
        }
        for log in logs
    ]
```

- `Depends(get_db)` — сесія, як у `read_root`;
- `db.query(VisitLog).all()` — підказка з завдання: `SELECT … FROM
  visit_logs`, список об'єктів;
- list comprehension — з кожного об'єкта словник з двома полями;
  `datetime` FastAPI сам перетворює на рядок ISO.

Перезібрано (`up -d --build` — змінився код), `GET /logs` → 200:

```json
[{"ip":"172.22.0.1","visited_at":"2026-10-16T17:49:20.378363"},
 {"ip":"172.22.0.2","visited_at":"2026-10-16T17:49:20.532846"},
 …]
```

Час — UTC (1.4h): 17:49 у базі = 20:49 за Києвом. `172.22.0.2` — той
запит із контейнера `db`.

### 1.4n. Завдання викладача — три частини

Текст із групового чату (16 жовтня 2026, 21:15):

1. **`/logs`** — `@app.get("/logs")`, через SQLAlchemy прочитати всі
   записи `VisitLog` (або останні 10), повернути JSON з IP та часом.
   Підказка: `db.query(VisitLog).all()`.
2. **Динамічний заголовок** — `APP_TITLE="Production FastApi Service"`
   в `environment` сервісу `web`, у `main.py` —
   `FastAPI(title=os.getenv("APP_TITLE", "Default Title"))`, перевірити
   в `/docs`.
3. **Збереження даних** — кілька разів відкрити головну, `docker-compose
   down` (без видалення томів), `up -d`, перевірити лічильник і `/logs`.

**1** — розділ 1.4m.

**2.** У `docker-compose.yml`:

```yaml
    environment:
      - ENVIRONMENT=production
      - APP_TITLE=Production FastApi Service
```

У `main.py`:

```python
app = FastAPI(title=os.getenv("APP_TITLE", "Default Title"))
```

Лапки в YAML не потрібні: у формі списку `- KEY=value` усе після `=`
— значення, разом із пробілами. Якщо написати
`- APP_TITLE="Production FastApi Service"`, лапки **потраплять у
заголовок**.

Перевірено (`up -d --build` — змінився і код, і compose):

```
/docs          → <title>Production FastApi Service - Swagger UI</title>
/openapi.json  → info.title = "Production FastApi Service"
```

`"Default Title"` — запасне значення, коли змінної немає (запуск без
Docker).

**3.**

| Крок | Результат |
|---|---|
| `GET /` ×3 | `total_visits` 11 → 12 → 13 |
| `GET /logs` | 13 записів |
| `docker compose down` | контейнери й мережа `Removed`; том `docker-demo-app_pgdata` **лишився** в `docker volume ls` |
| `docker compose up -d` | мережа й контейнери створені заново |
| `GET /` | `total_visits` = **14** (продовжив, а не з 1) |
| `GET /logs` | 14 записів — старі на місці |

`docker-compose` (з дефісом) у завданні — стара команда Compose v1.
У Docker Desktop вона лишилась як аліас: `docker-compose version` →
`Docker Compose version v5.0.0-desktop.1`, тобто те саме, що
`docker compose`.

### 1.5. Команди

```powershell
cd "D:\PY\Урок 19\практика\docker-demo-app"
docker compose up -d --build
curl.exe http://localhost:8021/
curl.exe http://localhost:8021/db
docker compose logs web
docker compose down          # дані в pgdata лишаються
```

---
