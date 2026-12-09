"""Крок 3: рядок за іменем колонки і транзакція.

Дві незручності з кроку 1-2 прибираємо:
    * `row_factory` дає доступ до полів за іменем, а не за номером;
    * `with connection` сам робить commit або rollback.

Запуск:
    python step_03_rows_and_transactions.py
"""

import sqlite3


def build_database() -> sqlite3.Connection:
    """Створює базу в пам'яті й вмикає доступ до полів за іменем."""
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE books (
            id     INTEGER PRIMARY KEY,
            title  TEXT    NOT NULL,
            price  REAL    NOT NULL,
            stock  INTEGER NOT NULL CHECK (stock >= 0)
        )
        """
    )
    connection.executemany(
        "INSERT INTO books (title, price, stock) VALUES (?, ?, ?)",
        [("Кобзар", 250.0, 5), ("Тигролови", 310.0, 2), ("Місто", 180.0, 0)],
    )
    connection.commit()
    return connection


def sell(connection: sqlite3.Connection, book_id: int, count: int) -> None:
    """Зменшує залишок книги. Кидає помилку, якщо на складі не вистачає."""
    with connection:
        connection.execute(
            "UPDATE books SET stock = stock - ? WHERE id = ?",
            (count, book_id),
        )


def show(connection: sqlite3.Connection, note: str) -> None:
    """Друкує весь склад із поясненням, у який момент це знімок."""
    print(note)
    for row in connection.execute("SELECT id, title, stock FROM books"):
        print(f"  {row['id']}. {row['title']:<12} залишок: {row['stock']}")
    print()


def main() -> None:
    """Показує доступ за іменем і відкат транзакції при помилці."""
    connection = build_database()

    first = connection.execute("SELECT * FROM books WHERE id = 1").fetchone()
    print("Один рядок:", tuple(first))
    print("За іменем:", first["title"], first["price"])
    print("Список колонок:", first.keys())
    print()

    show(connection, "Склад на початку:")

    sell(connection, book_id=1, count=2)
    show(connection, "Після продажу 2 шт. 'Кобзаря':")

    try:
        sell(connection, book_id=2, count=99)
    except sqlite3.IntegrityError as error:
        print("База не дозволила:", error)
        print()

    show(connection, "Склад після невдалої операції:")

    connection.close()


if __name__ == "__main__":
    main()
