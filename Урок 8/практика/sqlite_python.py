"""SQL із Python: модуль sqlite3 зі стандартної бібліотеки.

Запуск:
    python sqlite_python.py
"""

import sqlite3

from db import memory_database


def read_rows(connection: sqlite3.Connection) -> None:
    """fetchone, fetchall і звичайний цикл по курсору."""
    cursor = connection.execute("SELECT id, title, price FROM books ORDER BY id")
    first = cursor.fetchone()
    print("перший рядок:", tuple(first))
    print("ще два:", [tuple(row) for row in cursor.fetchmany(2)])
    print("решта:", len(cursor.fetchall()), "рядків")

    print("\nrow_factory=Row дозволяє звертатись за іменем:")
    row = connection.execute("SELECT title, price FROM books WHERE id = 1").fetchone()
    print(f"  {row['title']} коштує {row['price']}")


def placeholders(connection: sqlite3.Connection) -> None:
    """Параметри запиту: ? для позиційних, :name для іменованих."""
    rows = connection.execute(
        "SELECT title, price FROM books WHERE price > ? AND stock > ?",
        (250, 0),
    ).fetchall()
    print("\nдорожчі за 250 і в наявності:", [row["title"] for row in rows])

    rows = connection.execute(
        "SELECT title FROM books WHERE year BETWEEN :start AND :end",
        {"start": 1900, "end": 1930},
    ).fetchall()
    print("написані в 1900-1930:", [row["title"] for row in rows])


def injection(connection: sqlite3.Connection) -> None:
    """Чому не можна склеювати запит рядками."""
    evil = "1 OR 1=1"
    bad_sql = f"SELECT COUNT(*) AS n FROM books WHERE id = {evil}"
    print("\nсклеїли руками:", bad_sql)
    print("  повернулось книг:", connection.execute(bad_sql).fetchone()["n"])

    safe = connection.execute(
        "SELECT COUNT(*) AS n FROM books WHERE id = ?", (evil,)
    ).fetchone()
    print("  через параметр повернулось:", safe["n"])


def write_rows(connection: sqlite3.Connection) -> None:
    """INSERT, executemany, lastrowid і rowcount."""
    cursor = connection.execute(
        "INSERT INTO genres (title) VALUES (?)", ("репортаж",)
    )
    print("\nновий жанр отримав id:", cursor.lastrowid)

    cursor = connection.executemany(
        "INSERT INTO authors (name, country, born_year) VALUES (?, ?, ?)",
        [
            ("Микола Хвильовий", "Україна", 1893),
            ("Іван Багряний", "Україна", 1906),
        ],
    )
    print("вставлено авторів:", cursor.rowcount)

    cursor = connection.execute("UPDATE books SET price = price * 1.1 WHERE stock = 0")
    print("подорожчало книг:", cursor.rowcount)


def transaction(connection: sqlite3.Connection) -> None:
    """Транзакція вручну: або обидві дії, або жодної."""
    connection.execute("BEGIN")
    try:
        connection.execute("UPDATE books SET stock = stock - 1 WHERE id = 3")
        connection.execute("UPDATE books SET stock = stock - 99 WHERE id = 2")
        connection.execute("COMMIT")
    except sqlite3.IntegrityError as error:
        connection.execute("ROLLBACK")
        print("\nвідкотили транзакцію:", error)

    stock = connection.execute("SELECT stock FROM books WHERE id = 3").fetchone()
    print("залишок книги 3 не змінився:", stock["stock"])


def foreign_keys(connection: sqlite3.Connection) -> None:
    """Зовнішній ключ не дає вставити посилання в нікуди."""
    try:
        connection.execute(
            "INSERT INTO books (title, author_id, year, price) VALUES (?, ?, ?, ?)",
            ("Книга-привид", 999, 2020, 100.0),
        )
    except sqlite3.IntegrityError as error:
        print("\nбаза не пустила:", error)


def main() -> None:
    """Проганяє всі приклади по базі в пам'яті."""
    connection = memory_database()
    read_rows(connection)
    placeholders(connection)
    injection(connection)
    write_rows(connection)
    transaction(connection)
    foreign_keys(connection)
    connection.close()


if __name__ == "__main__":
    main()
