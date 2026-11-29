# Урок 31 — практика: web_routing_monitoring

Проєкт викладача: Django 5.2 + застосунок `products` (JSON-в'юхи без БД),
маршрутизація через `include` з префіксом `products/`, статика для nginx,
Sentry.

## Запуск

```powershell
cd "D:\PY\Урок 31\практика"
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r web_routing_monitoring\requirements.txt

cd web_routing_monitoring
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py collectstatic --noinput
..\.venv\Scripts\python.exe manage.py runserver
```

Sentry вмикається лише зі змінною середовища (DSN у git не кладемо):

```powershell
$env:SENTRY_DSN = "https://...ingest.de.sentry.io/..."
```

## Адреси

| Адреса | В'юха | Відповідь |
|---|---|---|
| `/products/` | `product_list` | 200, `{"count": 3, "products": [...]}` |
| `/products/2/` | `product_detail` | 200, товар; `/products/9/` — 404 JSON |
| `/products/search/?q=tv` | `product_search` | 200, `{"query": "tv", ...}` |
| `/products/routing-demo/` | `routing_demo` | **500** — `reverse("products:home")`, а `home` закоментовано (як у викладача) |
| `/products/resolve-demo/` | `resolve_demo` | 200, розбір `/products/15/` через `resolve()` |
| `/products/sentry-test/` | `sentry_test` | 500 навмисно (`1 / 0`) — перевірка Sentry |
| `/admin/` | адмінка | 302 на логін |
| `/static/products/css/style.css` | — | віддає nginx зі `staticfiles/` (або `runserver` при `DEBUG=True`) |

## nginx (Windows)

Схема: браузер → nginx `:80` → `/static/` з диска, решта → `runserver :8000`.
Конфіг і команди — у конспекті, розділ 4. Коротко:

```powershell
cd <папка nginx>          # обов'язково: conf\ і logs\ шукаються від поточної папки
start nginx
.\nginx.exe -t
.\nginx.exe -s reload
```

## Що відрізняється від екрана викладача

- DSN — зі змінної `SENTRY_DSN`, а не рядком у `settings.py`.
- Код в'юхи `sentry_test` на екран не потрапив — взято з інструкції Sentry (Verify).
- Блок `location /static/` у `nginx.conf` на екран не потрапив — відновлено за результатом.
