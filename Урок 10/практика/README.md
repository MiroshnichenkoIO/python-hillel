# Практика уроку 10 — Django: перший проєкт на SQLite

Проєкт `mysite` з одним застосунком `blog`: модель `Post` → вбудований
`User` (той самий домен, що в проєкті викладача з уроку 9), список і
сторінка поста через шаблони, JSON-ендпоінт, адмінка, тести. База —
`db.sqlite3` поруч із `manage.py`, PostgreSQL не потрібен.

## Файли

| Файл | Про що |
|---|---|
| `mysite/manage.py` | пульт: `runserver`, `migrate`, `shell`, `test` … |
| `mysite/mysite/settings.py` | налаштування: `INSTALLED_APPS` (+`blog`), `DATABASES` (SQLite), мова `uk`, `Europe/Kyiv` |
| `mysite/mysite/urls.py` | кореневі маршрути: `admin/` і `include('blog.urls')` |
| `mysite/blog/models.py` | модель `Post` (FK на `settings.AUTH_USER_MODEL`, `Meta.ordering`, `__str__`) |
| `mysite/blog/migrations/0001_initial.py` | згенерована міграція |
| `mysite/blog/urls.py` | `hello/`, `/`, `posts/<int:pk>/`, `api/posts/` |
| `mysite/blog/views.py` | функції-view: `HttpResponse`, `render`, `get_object_or_404`, `JsonResponse` |
| `mysite/blog/templates/blog/` | `base.html` → `post_list.html`, `post_detail.html` |
| `mysite/blog/admin.py` | `PostAdmin` з `list_display`, фільтрами, пошуком |
| `mysite/blog/tests.py` | 4 тести через `self.client` |
| `mysite/seed.py` | суперкористувач `admin`/`secret` і три пости (замість `createsuperuser`) |

## Підготовка

```powershell
.\.venv-1\Scripts\Activate.ps1      # у новому терміналі VS Code
pip install django                  # уже стоїть: 6.1.1 в обох venv
```

## Запуск

```powershell
cd "d:\PY\Урок 10\практика\mysite"

python manage.py migrate            # створює db.sqlite3 та 11 таблиць
python seed.py                      # admin / secret + 3 пости
python manage.py runserver 8010     # 8000 зайнятий стороннім сервісом
```

- http://127.0.0.1:8010/hello/ — `Привіт з Django!`
- http://127.0.0.1:8010/ — список опублікованих постів
- http://127.0.0.1:8010/posts/1/ — пост; `/posts/3/` (чернетка) → 404
- http://127.0.0.1:8010/api/posts/ — JSON
- http://127.0.0.1:8010/admin/ — `admin` / `secret`

```powershell
python manage.py test               # Ran 4 tests ... OK
python manage.py shell              # from blog.models import Post; Post.objects.all()
```

## Другий проєкт: `jinja_site` — Django + Jinja2

Та сама модель і view, але шаблони на **Jinja2**: бекенд
`django.template.backends.jinja2.Jinja2` першим у `TEMPLATES`, DTL
другим (для адмінки). Шаблони в `blog/jinja2/blog/`, оточення з
функціями `url()` / `static()` — `jinja_site/jinja2.py`.

```powershell
cd "d:\PY\Урок 10\практика\jinja_site"
python manage.py migrate
python seed.py
python manage.py runserver 8011     # окремий порт, щоб обидва проєкти жили разом
python manage.py test               # Ran 2 tests ... OK
```

- http://127.0.0.1:8011/ — список (лічильник, `word_count()`, `loop.index` — Jinja2)
- http://127.0.0.1:8011/admin/ — `admin` / `secret`, працює на DTL

## Почати з нуля

Видалити `db.sqlite3`, знову `migrate` + `seed.py`. Міграції в
`blog/migrations/` не видаляти.
