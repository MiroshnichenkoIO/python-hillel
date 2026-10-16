# Урок 18 — Практика: Docker

Перевірено 13 жовтня 2026: Docker Desktop (Engine 29.1.3, Compose v5.0.0).

## 01_hello — перший контейнер

```powershell
cd "d:\PY\Урок 18\практика\01_hello"
docker build -t hello-py .
docker run --rm hello-py
```

Очікуваний вивід:

```
Привіт із контейнера!
Python: 3.12.14
ОС: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41
Ім'я машини: 76ac6824fd32
```

Порівняйте з `python -X utf8 hello.py` у `.venv` — там Python 3.12.9 і
Windows.

## ministore — Django + PostgreSQL у Docker Compose

Проєкт викладача з уроку 17, доданий для Docker:

| Файл | Що в ньому |
|---|---|
| `Dockerfile` | `python:3.12-slim`, залежності окремим шаром, `appuser`, gunicorn |
| `entrypoint.sh` | `migrate` + `collectstatic` + `exec "$@"` |
| `requirements.txt` | Django 6.1.1, debug-toolbar, gunicorn, psycopg, whitenoise |
| `.dockerignore` | `.env`, `.venv`, `db.sqlite3`, `__pycache__` |
| `.env.example` | зразок змінних оточення (скопіювати в `.env`) |
| `docker-compose.yml` | `db` (postgres:16 + healthcheck + том) і `web` (порт 8018) |
| `.gitattributes` | `*.sh` завжди з LF |
| `ministore/settings.py` | `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, БД — з оточення; whitenoise, `STATIC_ROOT` |
| `ministore/urls.py` | debug-toolbar лише при `DEBUG` |

### Запуск

```powershell
cd "d:\PY\Урок 18\практика\ministore"
copy .env.example .env
docker compose up -d --build
docker compose exec web python manage.py seed_store
docker compose exec web python manage.py createsuperuser
```

Відкрити http://localhost:8018/ (адмінка — `/admin/`, у нас `admin` /
`admin`).

### Перевірка

| URL | Код |
|---|---|
| `/` | 200 |
| `/?page=2` | 200 |
| `/admin/` | 302 |
| `/static/admin/css/base.css` | 200 |
| `/nope/` | 404 (179 байт, `DEBUG=0`) |

```powershell
docker compose exec web python manage.py shell -c "from django.db import connection; from store.models import Product; print(connection.vendor, Product.objects.count())"
# postgresql 100
```

### Зупинити

```powershell
docker compose down      # дані лишаються в томі pgdata
docker compose down -v   # разом з даними
```

### Без Docker

Без змінної `POSTGRES_DB` проєкт працює як раніше — SQLite і
`runserver` з `.venv`. Для цього `whitenoise 6.12.0` доставлено в обидва
venv (`.venv` і `.venv-1`). `.env` не потрапляє ні в git (`.gitignore`),
ні в образ (`.dockerignore`).
