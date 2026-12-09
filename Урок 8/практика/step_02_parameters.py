"""Крок 2: параметри запиту і чому не можна клеїти f-рядки.

Дані ніколи не вставляють у текст запиту руками. Для них є знак `?`:
база отримує запит і значення окремо, тому значення не може стати командою.

Запуск:
    python step_02_parameters.py
"""

import sqlite3


def build_database() -> sqlite3.Connection:
    """Створює базу в пам'яті з трьома книгами."""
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
    connection.executemany(
        "INSERT INTO books (title, price) VALUES (?, ?)",
        [("Кобзар", 250.0), ("Тигролови", 310.0), ("Місто", 180.0)],
    )
    connection.commit()
    return connection


def find_by_title(connection: sqlite3.Connection, title: str) -> tuple | None:
    """Правильно: значення йде окремо від запиту."""
    return connection.execute(
        "SELECT id, title, price FROM books WHERE title = ?",
        (title,),
    ).fetchone()


def find_by_title_broken(connection: sqlite3.Connection, title: str) -> list[tuple]:
    """Небезпечно: значення склеєне з текстом запиту."""
    return connection.execute(
        f"SELECT id, title, price FROM books WHERE title = '{title}'"
    ).fetchall()


def main() -> None:
    """Показує пошук за параметром і те, як ламається склеювання."""
    connection = build_database()

    print("Пошук через ?:")
    print(find_by_title(connection, "Кобзар"))
    print(find_by_title(connection, "Немає такої"))

    attack = "' OR '1'='1"

    print()
    print("Той самий пошук через ? з атакою всередині:")
    print(find_by_title(connection, attack))

    print()
    print("Склеювання f-рядком з тією ж атакою:")
    for row in find_by_title_broken(connection, attack):
        print(row)

    connection.close()


if __name__ == "__main__":
    main()
