# Практика уроку 13 — Views: FBV та CBV

Урок продовжує проєкт викладача з уроків 11–12, тому весь робочий код
лежить у `Урок 11/практика/DjangoProject2`. Старі функції (FBV) не
чіпали — поруч додано класові версії.

## Що додано в `DjangoProject2` на цьому уроці

| Файл | Про що |
|---|---|
| `my_app/views_cbv.py` | усі 13 views класами: `ListView`, `CreateView`, `UpdateView`, `DeleteView`, `FormView`, `TemplateView`, свій `TextView(View)` із шаблонним методом `get_lines()` |
| `my_app/urls_cbv.py` | маршрути з `.as_view()`, імена з префіксом `cbv_` |
| `DjangoProject2/urls.py` | `path("cbv/", include("my_app.urls_cbv"))` |
| `my_app/models.py` | модель `Book` (`title`, `author`, `published_year`, `price`, `description`) |
| `my_app/views.py` | за викладачем: `book_list_fbv`, `book_detail_fbv`, `BookListView` (`paginate_by = 5`), `BookDetailView` |
| `my_app/urls.py` | `fbv/books/`, `fbv/books/<int:pk>/`, `books/`, `books/<int:pk>/`; імена через дефіс: `book-list-fbv`, `book-detail-cbv`, … |
| `my_app/admin.py` | `BookAdmin` |
| `templates/my_app/book_list.html` | список із `{% for %}`, посиланнями `<a>` і пагінацією через `?page=` |
| `templates/my_app/book_detail.html` | картка книги |
| `migrations/0007_book`, `0008_book_description_book_price` | таблиця книг, 7 українських книжок |

## Запуск

```powershell
.\.venv\Scripts\Activate.ps1
cd "d:\PY\Урок 11\практика\DjangoProject2"

python manage.py migrate
python manage.py runserver 8013
```

- `/courses/` і `/cbv/courses/` — той самий список курсів, FBV і CBV
- `/cbv/courses/add/`, `/cbv/courses/<pk>/edit/`, `/cbv/courses/<pk>/delete/`
- `/fbv/books/` — усі книги, нові спочатку
- `/books/` — по 5 за абеткою, `?page=2` — решта
- `/books/<pk>/`, `/fbv/books/<pk>/` — картка
- `/admin/` — `admin` / `admin`

## Що саме перевірено прогонами

- `manage.py check` — 0 проблем;
- усі 13 GET-адрес FBV і CBV → 200, кількість SQL однакова;
- `/courses/999/edit/` → 404 обома способами;
- POST створення / редагування / видалення → 302, повідомлення
  `messages` ті самі;
- **POST на `/watch/` → 200, на `/cbv/watch/` → 405** — FBV метод не
  перевіряє, CBV пускає лише ті, для яких є метод у класі;
- HTTP DELETE на `/cbv/courses/<pk>/delete/` видаляє курс;
- `/books/` → 200, `?page=2` → 200, `?page=3` → 404;
- `/books/999/`, `/fbv/books/999/` → 404;
- `DetailView` з параметром `<int:book_id>` замість `pk` →
  `AttributeError`;
- `SuccessMessageMixin` правіше за `CreateView` — курс створено, а
  повідомлення немає;
- у `urls.py` клас без `.as_view()` → `TypeError` тільки під час
  запиту.
