"""Найчастіший запит у житті: дістати рядок за id.

Ліворуч SQLite (`?`), праворуч PostgreSQL (`%s`) — SQL той самий,
відрізняється лише знак параметра.

Запуск:
    python query_by_id.py
"""

import sqlite3

import psycopg2
import psycopg2.extras

from db import memory_database

DSN = "host=127.0.0.1 port=5432 dbname=shop user=postgres password=secret"


def get_book_sqlite(connection: sqlite3.Connection, book_id: int) -> dict | None:
    """SQLite: параметр позначається знаком питання."""
    row = connection.execute(
        "SELECT id, title, price FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    return dict(row) if row else None


def get_book_postgres(connection, book_id: int) -> dict | None:
    """PostgreSQL: той самий запит, але параметр — %s."""
    with connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
        cursor.execute(
            "SELECT id, title, price FROM books WHERE id = %s",
            (book_id,),
        )
        row = cursor.fetchone()
    return dict(row) if row else None


def get_books_by_ids(connection, ids: list[int]) -> list[tuple]:
    """Кілька id одразу: список передається одним параметром."""
    with connection.cursor() as cursor:
        # ANY(%s) приймає список Python як масив — зручніше за IN (%s, %s, %s)
        cursor.execute(
            "SELECT id, title FROM books WHERE id = ANY(%s) ORDER BY id", (ids,)
        )
        return cursor.fetchall()


def update_by_id(connection, book_id: int, new_price: float) -> tuple | None:
    """UPDATE із поверненням зміненого рядка."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE books SET price = %s WHERE id = %s RETURNING id, title, price",
            (new_price, book_id),
        )
        print("  рядків змінено:", cursor.rowcount)
        return cursor.fetchone()


def wrong_ways(connection) -> None:
    """Три способи зробити неправильно."""
    print("\n=== Як НЕ треба ===")
    book_id = "1 OR 1=1"

    with connection.cursor() as cursor:
        cursor.execute(f"SELECT COUNT(*) FROM books WHERE id = {book_id}")
        print("  f-рядок -> повернулось книг:", cursor.fetchone()[0], "(ін'єкція)")

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT title FROM books WHERE id = %s", 1)
    except TypeError as error:
        print("  параметр без коми:", error)

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT title FROM books WHERE id = '%s'", (1,))
            print("  у лапках -> ", cursor.fetchall())
    except psycopg2.Error as error:
        print("  %s у лапках:", str(error).strip().splitlines()[0])


def main() -> None:
    """Показує один і той самий запит у SQLite та PostgreSQL."""
    lite = memory_database()
    print("SQLite  :", get_book_sqlite(lite, 1))
    print("SQLite  :", get_book_sqlite(lite, 999), "<- fetchone() дав None")
    lite.close()

    connection = psycopg2.connect(DSN)
    connection.autocommit = True
    print("Postgres:", get_book_postgres(connection, 1))
    print("Postgres:", get_book_postgres(connection, 999), "<- немає такого id")
    print("кілька id:", get_books_by_ids(connection, [1, 3, 5]))

    print("\nUPDATE за id:")
    print("  ", update_by_id(connection, 1, 255.0))
    update_by_id(connection, 1, 250.0)

    wrong_ways(connection)
    connection.close()


if __name__ == "__main__":
    main()
