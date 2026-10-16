# Практика уроку 14 — Views: Mixins та обробка помилок

Урок продовжує проєкт викладача з уроків 11–13, тому весь робочий код
лежить у `Урок 11/практика/DjangoProject2`.

## Що додано в `DjangoProject2` на цьому уроці

| Файл | Про що |
|---|---|
| `my_app/mixins.py` | `request_label()`, `ActionLoggingMixin` (журнал дій у `dispatch`), `NightWorkMixin` (завдання: попередження з 22:00 до 07:00), `OwnerQuerysetMixin`, `AuthorFormMixin`, `PageTitleMixin` |
| `my_app/models.py` | модель `Article` (`title`, `content`, `author` → користувач, `created_at`) |
| `my_app/forms.py` | `ArticleForm` — лише `title` і `content`, автор не в формі |
| `my_app/views.py` | `UserArticleListView` (`LoginRequiredMixin`, свої статті), `ArticleCreateView` (`form_valid` ставить автора), `ArticleListView`, `ArticleDetailView`, `custom_page_not_found_view`, `custom_server_error_view` |
| `my_app/urls.py` | `articles/`, `articles/create/`, `articles/<int:pk>/`, `my-articles/` |
| `my_app/admin.py` | `ArticleAdmin` |
| `DjangoProject2/urls.py` | `handler404`, `handler500` |
| `DjangoProject2/settings.py` | `LOGGING`: логер `my_app.actions` → консоль і `user_actions.log` |
| `templates/error/404.html`, `500.html` | свої сторінки помилок |
| `templates/my_app/article_*.html`, `user_article_list.html` | статті, форма, блок `messages` |
| `migrations/0009_article` | таблиця статей |

## Запуск

```powershell
.\.venv\Scripts\Activate.ps1
cd "d:\PY\Урок 11\практика\DjangoProject2"

python manage.py migrate
python manage.py runserver 8013
```

- `/articles/` — усі статті (вночі — попередження)
- `/articles/<pk>/` — одна стаття
- `/articles/create/` — нова стаття (лише після входу)
- `/my-articles/` — свої статті (лише після входу)
- `/admin/` — `admin` / `admin`; вхід через адмінку діє й для сайту
- журнал дій — `user_actions.log` у корені проєкту

Сторінки входу `/accounts/login/` у проєкті поки немає — анонім після
redirect бачить 404.

## Що саме перевірено прогонами

- `manage.py check` — 0 проблем; `pycodestyle` і `pyflakes` для
  `mixins.py` — чисто;
- анонім на `/my-articles/`, `/articles/create/` → 302 на
  `/accounts/login/?next=...`; POST аноніма нічого не створює;
- кожен користувач бачить у `/my-articles/` лише свої статті;
- POST з підсунутим `author=ivan` → автор усе одно поточний
  користувач;
- без `form_valid` → `IntegrityError: NOT NULL ... author_id`; без
  `return` → `ValueError: didn't return an HttpResponse`;
- `ArticleForm` з полями `Course` (як на екрані викладача) →
  `FieldError: Unknown field(s)`, проєкт не стартує;
- міксин правіше `ListView` → захист мовчки вимкнено, анонім бачить усе;
- `handler404`/`handler500` при `DEBUG=True` ігноруються, при
  `DEBUG=False` — свої сторінки; без `ALLOWED_HOSTS` → 400;
- `Http404` у лозі — один рядок `WARNING`, справжній виняток — `ERROR`
  з трейсом;
- нічний міксин: 21:59 і 07:00 — без попередження, 22:00 … 06:59 — з
  попередженням (час підмінено через `mock.patch`).
