# Практика уроку 11 — моделі та Django ORM на SQLite

Проєкт `orm_lab` із застосунком `library`. Домен навмисно багатший за
домашній магазин, бо на ньому видно всі три види зв'язків одразу:

```
Publisher ──1:N──> Book <──M:N──> Author
                    │  (через Authorship із роллю)
                    └──1:1──> BookDetail
```

Після `seed.py` у базі: 3 видавництва, 6 авторів, 8 книг, 11 зв'язків
книга–автор, 2 картки деталей. Усі числа в конспекті — з прогонів цих
скриптів.

## Файли

| Файл | Про що |
|---|---|
| `orm_lab/library/models.py` | усі типи полів, `choices`, `Meta` з `indexes`/`constraints`, FK/M2M/1:1, свій `BookQuerySet` |
| `orm_lab/library/migrations/0001_initial.py` | згенерована міграція |
| `orm_lab/seed.py` | `admin`/`admin` + тестові дані (ідемпотентний) |
| `orm_lab/step_01_fields.py` | поля, `choices`, `Meta`, `CheckConstraint`, `full_clean`, `auto_now` |
| `orm_lab/step_02_lazy.py` | **лінивість QuerySet**: коли SQL летить, кеш, `count` проти `len`, зрізи |
| `orm_lab/step_03_lookups.py` | lookups, `Q`, `F`, `values`/`values_list`, `order_by`, пастка `distinct` |
| `orm_lab/step_04_relations.py` | 1:N, M:N через `through`, 1:1, `on_delete=PROTECT` |
| `orm_lab/step_05_aggregate.py` | `aggregate`/`annotate`, WHERE проти HAVING, `Count(distinct=True)` |
| `orm_lab/step_06_nplus1.py` | N+1 із лічильником запитів, `select_related`/`prefetch_related`/`Prefetch` |
| `orm_lab/step_07_write.py` | `save`/`create`/`update`/`bulk_create`/`get_or_create`/`atomic` |
| `orm_lab/step_08_select.py` | анатомія `SELECT`: кожна частина SQL з уроку 8 і її ORM-відповідник |
| `orm_lab/step_09_managers.py` | `objects`, свої менеджери, `_default_manager`, менеджери зв'язків |
| `orm_lab/step_10_search.py` | пошук через анотації, кирилиця в SQLite, `Case/When`, ранжування |
| `orm_lab/step_11_optimize.py` | оптимізація: лічильник запитів, `bulk_create`, `in_bulk`, `iterator`, `explain()`, індекси |

## Запуск

```powershell
.\.venv\Scripts\Activate.ps1
cd "d:\PY\Урок 11\практика\orm_lab"

python manage.py migrate      # створює db.sqlite3
python seed.py                # admin / admin + дані

python step_01_fields.py      # і далі по порядку step_02 … step_07
```

Скрипти читають базу й прибирають за собою — після `step_07` у базі
знову 8 книг. Порядок не принциповий, але кроки написані як розповідь.

```powershell
python manage.py runserver 8012    # 8010 і 8011 зайняті проєктами уроку 10
python manage.py shell             # from library.models import Book
```

## Що саме перевірено прогонами

- побудова ланцюжка `filter().exclude().order_by()` — **0 запитів**,
  ітерація — **1**;
- N+1 на 8 книгах: **9 запитів** → `select_related` **1** →
  `select_related` + `prefetch_related` **2** замість 17;
- `annotate` після `filter` проти `filter` після `annotate`: n=3 проти
  **n=9** на тих самих даних;
- `Count` без `distinct=True` на двох зв'язках: **6 книг** замість 3;
- `values_list("genre").distinct()` повертає **8** значень через
  `Meta.ordering`;
- `icontains` **не знаходить** кирилицю в SQLite;
- `CheckConstraint` і `UniqueConstraint` реально кидають `IntegrityError`;
- `transaction.atomic()` відкочує обидва `create()`.

## Почати з нуля

Видалити `db.sqlite3`, знову `migrate` + `seed.py`. Міграції в
`library/migrations/` не видаляти.

---

## Проєкт за викладачем: `DjangoProject2`

Викладач веде той самий приклад, що й на уроці 10, а наприкінці заняття
дав завдання — **логістична система, 4 таблиці**. Фінальний стан проєкту
— рівно це завдання, без зайвого: моделі + одна міграція. Демо-скрипти,
що були тут по ходу заняття, переїхали в конспект (розділ 19) у вигляді
результатів; повні версії тих самих прийомів — у `orm_lab/step_*.py`.

| Файл | Про що |
|---|---|
| `DjangoProject2/my_app/models.py` | `Warehouse`, `Product` (+`is_active`), `WarehouseStock`, `Order` (+`Status`), `OrderItem` |
| `DjangoProject2/my_app/managers.py` | `ActiveManager`; `WarehouseStockManager.reserve()` — задача 2 |
| `DjangoProject2/my_app/views.py` | `orders_report_view` — задача 3 (`select_related` + `Prefetch`) |
| `DjangoProject2/seed.py` | тестові дані під три задачі (ідемпотентний) |
| `DjangoProject2/task1_complex_query.py` | задача 1: `Q` + `annotate` + `Exists`/`OuterRef` |
| `DjangoProject2/task2_reserve.py` | задача 2: резерв 3 → OK, резерв 100 → `InsufficientStock` |
| `DjangoProject2/task3_report_queries.py` | задача 3: 15 запитів → 2, через `connection.queries` |

```powershell
cd "d:\PY\Урок 11\практика\DjangoProject2"
python manage.py migrate
python seed.py
python task1_complex_query.py
python task2_reserve.py
python task3_report_queries.py
python manage.py runserver 8013
```

- `/` — `Hello, world…`
- `/info/` — шаблон
- `/orders/` — звіт задачі 3
- `/admin/` — `admin` / `admin`

**Перевірено:** `manage.py check` — 0 проблем; задача 1 дає рівно
Ноутбук і Рюкзак; задача 2 — `BEGIN / SELECT / UPDATE / COMMIT`, без
`FOR UPDATE` (SQLite); задача 3 — `/orders/` → 200 за 2 запити.
