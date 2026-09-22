# Практика уроку 12 — адмінка та форми

Урок продовжує проєкт викладача з уроку 11, тому весь робочий код лежить
у `Урок 11/практика/DjangoProject2`. Тут — тільки файли, підготовані під
структуру викладача для здачі.

## Що додано в `DjangoProject2` на цьому уроці

| Файл | Про що |
|---|---|
| `my_app/models.py` | нові моделі `Student`, `Category`, `Course` (+`TextChoices`), `Lesson`; `verbose_name`/`help_text` до полів |
| `my_app/forms.py` | `FeedbackForm` (`Form`), `StudentForm`, `CourseForm` із валідацією, `ProductForm` |
| `my_app/widgets.py` | свої віджети `SkuInput`, `PriceInput`, `DateInput`, міксин `BootstrapFormMixin` |
| `my_app/views.py` | `course_list/create/edit/delete_view`, `feedback_view`, `product_list/create_view` |
| `my_app/admin.py` | `CourseAdmin` з інлайном уроків, діями, обчислювальною колонкою; `CategoryAdmin`, `StudentAdmin`, `OrderAdmin` |
| `my_app/management/commands/seed_data.py` | своя команда `manage.py seed_data` |
| `templates/my_app/course_form.html` | явний рендеринг полів + `form.errors` |
| `templates/my_app/course_list.html` | список курсів, `messages` |
| `templates/my_app/course_confirm_delete.html` | підтвердження видалення (POST) |
| `migrations/0003…0006` | `Course`+`Student`, `Lesson`, підписи полів, `Category` |

## Запуск

```powershell
.\.venv\Scripts\Activate.ps1
cd "d:\PY\Урок 11\практика\DjangoProject2"

python manage.py migrate
python manage.py seed_data          # ідемпотентно; --clear зносить замовлення
python manage.py runserver 8013
```

- `/courses/` — список курсів
- `/courses/add/` — форма створення (завдання 1–2)
- `/courses/<pk>/edit/` — редагування
- `/feedback/` — форма без моделі
- `/products/add/` — форма зі своїми віджетами
- `/admin/` — `admin` / `admin` (завдання 3)

## Домашнє завдання — під структуру викладача

`task1/courses/forms.py` — `CourseForm` у вигляді, який запускається з
моделлю викладача (`LEVEL_CHOICES`, рівень `"advanced"` малими). Перевірено
окремим прогоном на копії його моделі.

## Що саме перевірено прогонами

- `manage.py check` — 0 проблем;
- `GET /courses/add/` → 200, `csrf` у формі, усі поля відрендерені явно;
- невалідний POST → 200, помилка `clean_title()` під полем, помилка
  `clean()` у блоці зверху;
- валідний POST → **302** на `/courses/`, F5 не дублює запис;
- редагування через `instance=` → `UPDATE`, той самий `pk`;
- видалення тільки POST-ом, GET показує підтвердження;
- `clean_title`: 4 символи → помилка, 5 → OK, «Тестовий»/«Test» → помилка;
- `clean()`: advanced 499.99 → помилка, 500.00 → OK, beginner 100 → OK;
- без `{% csrf_token %}` → **403**;
- адмінка: усі сторінки 200, колонка тривалості рахується через
  `annotate(Sum)` (Django базовий — 225 хв), `LessonInline` у картці курсу,
  дія «Опублікувати вибрані курси»;
- `/admin/my_app/order/` — 9 запитів завдяки `list_select_related` +
  `prefetch_related`;
- `SET_NULL`: видалив категорію — курс лишився з `category=None`;
- `unique_together` у `Lesson` реально кидає `IntegrityError`.
