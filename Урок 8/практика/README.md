# Практика уроку 8 — SQL

Усе працює на **SQLite** з модуля `sqlite3` стандартної бібліотеки:
нічого встановлювати не треба, база — це один файл `shop.db` або взагалі
пам'ять процесу. Синтаксис запитів той самий, що в MySQL і PostgreSQL,
відмінності позначені в конспекті.

## Файли

| Файл | Про що |
|---|---|
| `01_schema.sql` | DDL: таблиці, типи, PRIMARY KEY, FOREIGN KEY, CHECK |
| `02_seed.sql` | наповнення даними (книгарня: автори, книги, замовлення) |
| `03_select.sql` | SELECT, WHERE, LIKE, BETWEEN, ORDER BY, LIMIT, CASE |
| `04_aggregate.sql` | COUNT/SUM/AVG/MIN/MAX, GROUP BY, HAVING |
| `05_join.sql` | INNER / LEFT / CROSS / SELF JOIN, зв'язок «багато до багатьох» |
| `06_subquery.sql` | підзапити, EXISTS, CTE (`WITH`), віконні функції |
| `07_change.sql` | INSERT, UPDATE, DELETE, транзакції, UPSERT, RETURNING |
| `08_normalization.sql` | 0НФ → 1НФ → 2НФ → 3НФ на одній таблиці |
| `db.py` | спільні функції: створити базу, надрукувати результат |
| `run_sql.py` | проганяє .sql-файл і друкує кожен запит із відповіддю |
| `storage_demo.py` | сховище зсередини: файл, сторінки, `sqlite_master`, PRAGMA |
| `connection_demo.py` | з'єднання: `connect`, курсор, `commit`, `with`, блокування |
| `pagination_demo.py` | `LIMIT`/`OFFSET`, чому глибокий OFFSET повільний, keyset |
| `keys_demo.py` | ключі: первинний, складений, зовнішній, сурогатний / природний |
| `01_schema_postgres.sql` | та сама схема під PostgreSQL — видно всі відмінності |
| `postgres_demo.py` | підключення через `psycopg2`, `%s` замість `?` |
| `sqlite_python.py` | SQL із Python: курсор, параметри `?`, транзакції, ін'єкція |
| `anomalies_demo.py` | три аномалії ненормалізованої таблиці на живих даних |
| `indexes_demo.py` | EXPLAIN QUERY PLAN і заміри до/після індексу |
| `task_queries.md` | завдання: написати запити самому |

## Запуск

```bash
cd "d:\PY\Урок 8\практика"

python run_sql.py 03_select.sql     # один файл
python run_sql.py                   # усі файли з запитами
python sqlite_python.py
python anomalies_demo.py
python indexes_demo.py
```

Кожен запуск `run_sql.py` створює базу **заново в пам'яті**, тому попередні
експерименти нічому не заважають.

## Якщо хочеться справжній файл бази

```python
from db import build_database

connection = build_database()          # створить shop.db поруч зі скриптами
```

Далі `shop.db` відкривається будь-яким переглядачем SQLite (наприклад,
розширенням SQLite Viewer для VS Code) або командним рядком:

```bash
sqlite3 shop.db
sqlite> .tables
sqlite> .schema books
sqlite> SELECT * FROM books LIMIT 3;
sqlite> .quit
```

## Дрібниця про `run_sql.py`

Він ділить файл на запити просто по `;`. Для навчальних скриптів цього
досить, але крапка з комою всередині рядка (`'; '`) такий поділ ламає —
у справжніх інструментах стоїть повноцінний розбір SQL.
