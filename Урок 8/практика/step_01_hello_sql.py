"""Крок 1: перша база даних за 20 рядків.

База SQLite — це або файл на диску, або пам'ять процесу (":memory:").
Тут беремо пам'ять: після виходу зі скрипта не лишиться нічого.

Запуск:
    python step_01_hello_sql.py
"""

import sqlite3


def main() -> None:
    """Створює таблицю, кладе три рядки, читає їх назад."""
    connection = sqlite3.connect(":memory:")

    connection.execute(
        """
        CREATE TABLE books (
            id     INTEGER PRIMARY KEY,
            title  TEXT    NOT NULL,
            price  REAL    NOT NULL
        )
        """
    )

    connection.execute("INSERT INTO books (title, price) VALUES ('Кобзар', 250.0)")
    connection.execute("INSERT INTO books (title, price) VALUES ('Тигролови', 310.0)")
    connection.execute("INSERT INTO books (title, price) VALUES ('Місто', 180.0)")

    rows = connection.execute("SELECT id, title, price FROM books").fetchall()

    print("Що лежить у таблиці books:")
    for row in rows:
        print(row)

    print()
    print("Тип одного рядка:", type(rows[0]))

    connection.close()


if __name__ == "__main__":
    main()
