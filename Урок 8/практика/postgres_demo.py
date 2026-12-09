"""Те саме, але через PostgreSQL: підключення, схема, запити.

Потрібен запущений сервер. Найшвидше — у Docker:

    docker run --name pg-lesson8 -e POSTGRES_PASSWORD=secret \\
        -e POSTGRES_DB=shop -p 5432:5432 -d postgres:16

Запуск:
    python postgres_demo.py
"""

import os
from pathlib import Path

import psycopg2
import psycopg2.extras

BASE_DIR = Path(__file__).parent

DSN = os.environ.get(
    "LESSON8_DSN",
    "host=127.0.0.1 port=5432 dbname=shop user=postgres password=secret",
)


def build(connection) -> None:
    """Створює схему і наливає дані тими самими .sql-файлами."""
    schema = (BASE_DIR / "01_schema_postgres.sql").read_text(encoding="utf-8")
    seed = (BASE_DIR / "02_seed.sql").read_text(encoding="utf-8")
    with connection.cursor() as cursor:
        cursor.execute(schema)
        cursor.execute(seed)
        for table in ("authors", "genres", "books", "customers", "orders", "order_items"):
            cursor.execute(
                "SELECT setval(pg_get_serial_sequence(%s, 'id'), "
                "COALESCE((SELECT MAX(id) FROM " + table + "), 1))",
                (table,),
            )
    connection.commit()


def show(connection, sql: str, title: str) -> None:
    """Друкує результат запиту рядками-словниками."""
    print(f"\n=== {title} ===")
    with connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
        cursor.execute(sql)
        for row in cursor.fetchall():
            print("  ", dict(row))


def main() -> None:
    """Підключається до Postgres і проганяє кілька запитів уроку."""
    try:
        connection = psycopg2.connect(DSN)
    except psycopg2.OperationalError as error:
        print("Не вдалось підключитись до PostgreSQL.")
        print(f"  DSN: {DSN}")
        print(f"  причина: {str(error).strip()}")
        print("\nПідняти сервер у Docker:")
        print("  docker run --name pg-lesson8 -e POSTGRES_PASSWORD=secret \\")
        print("      -e POSTGRES_DB=shop -p 5432:5432 -d postgres:16")
        return

    with connection:
        print("Підключено:", connection.get_dsn_parameters()["dbname"])
        with connection.cursor() as cursor:
            cursor.execute("SELECT version()")
            print(cursor.fetchone()[0].split(",")[0])

        build(connection)

        show(
            connection,
            "SELECT b.title, a.name AS author FROM books b "
            "JOIN authors a ON a.id = b.author_id ORDER BY b.price DESC LIMIT 3",
            "JOIN + LIMIT — синтаксис не змінився",
        )
        show(
            connection,
            "SELECT country, COUNT(*) AS n FROM authors GROUP BY country ORDER BY n DESC",
            "GROUP BY — теж без змін",
        )

        # Параметри тут %s, а не ? — це відмінність драйвера, не мови SQL.
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO genres (title) VALUES (%s) RETURNING id, title",
                ("репортаж",),
            )
            print("\nRETURNING віддав:", cursor.fetchone())

        show(
            connection,
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' ORDER BY table_name",
            "каталог: information_schema замість sqlite_master",
        )

    connection.close()


if __name__ == "__main__":
    main()
