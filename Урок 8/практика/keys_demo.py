"""Ключі таблиць: первинний, складений, зовнішній, сурогатний і природний.

Запуск:
    python keys_demo.py
"""

import sqlite3

from db import memory_database


def primary_key_guards() -> None:
    """Первинний ключ = унікальність + (у нормальних СУБД) NOT NULL."""
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)")
    connection.execute("INSERT INTO t VALUES (1, 'перший')")

    print("=== 1. Що гарантує PRIMARY KEY ===")
    try:
        connection.execute("INSERT INTO t VALUES (1, 'дубль')")
    except sqlite3.IntegrityError as error:
        print("  дубль id:", error)

    connection.execute("INSERT INTO t (name) VALUES ('без id')")
    print("  id можна не вказувати, база дасть свій:",
          connection.execute("SELECT id, name FROM t ORDER BY id").fetchall())

    # Пастка SQLite: у текстовому PRIMARY KEY NULL дозволений (історична вада).
    connection.execute("CREATE TABLE s (code TEXT PRIMARY KEY, name TEXT)")
    connection.execute("INSERT INTO s VALUES (NULL, 'а')")
    connection.execute("INSERT INTO s VALUES (NULL, 'б')")
    print("  SQLite пустив два NULL у TEXT PRIMARY KEY:",
          connection.execute("SELECT COUNT(*) FROM s").fetchone()[0], "рядки")
    print("  тому в SQLite пишуть TEXT PRIMARY KEY NOT NULL; у Postgres це зайве")
    connection.close()


def rowid_and_reuse() -> None:
    """INTEGER PRIMARY KEY — це псевдонім rowid, і номери можуть повторно братись."""
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE a (id INTEGER PRIMARY KEY, name TEXT)")
    connection.execute("CREATE TABLE b (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT)")

    print("\n=== 2. INTEGER PRIMARY KEY проти AUTOINCREMENT ===")
    for table in ("a", "b"):
        connection.executemany(
            f"INSERT INTO {table} (name) VALUES (?)", [("х",), ("у",), ("z",)]
        )
        connection.execute(f"DELETE FROM {table} WHERE id = 3")
        connection.execute(f"INSERT INTO {table} (name) VALUES ('новий')")
        rows = connection.execute(f"SELECT id, name FROM {table} ORDER BY id").fetchall()
        label = "звичайний" if table == "a" else "AUTOINCREMENT"
        print(f"  {label:<14} {rows}")
    print("  без AUTOINCREMENT id = 3 перевикористався — старі посилання «оживають»")

    print("  rowid існує завжди:",
          connection.execute("SELECT rowid, id, name FROM a LIMIT 1").fetchone())
    connection.close()


def composite_key() -> None:
    """Складений ключ: унікальна пара, а не кожен стовпець окремо."""
    connection = memory_database()
    print("\n=== 3. Складений ключ book_genres(book_id, genre_id) ===")
    print("  книга 4 вже має жанри:",
          [row["genre_id"] for row in
           connection.execute("SELECT genre_id FROM book_genres WHERE book_id = 4")])

    connection.execute("INSERT INTO book_genres VALUES (4, 5)")
    print("  пара (4, 5) — нова, пройшла")
    try:
        connection.execute("INSERT INTO book_genres VALUES (4, 5)")
    except sqlite3.IntegrityError as error:
        print("  та сама пара вдруге:", error)
    connection.close()


def foreign_key_rules() -> None:
    """Зовнішній ключ: посилання має вести на існуючий рядок."""
    connection = memory_database()
    print("\n=== 4. Зовнішній ключ ===")
    try:
        connection.execute(
            "INSERT INTO books (title, author_id, year, price) VALUES (?, ?, ?, ?)",
            ("Книга-привид", 999, 2020, 100.0),
        )
    except sqlite3.IntegrityError as error:
        print("  посилання в нікуди:", error)

    try:
        connection.execute("DELETE FROM authors WHERE id = 1")
    except sqlite3.IntegrityError as error:
        print("  видалити автора, у якого є книги (RESTRICT):", error)

    before = connection.execute(
        "SELECT COUNT(*) FROM book_genres WHERE book_id = 8"
    ).fetchone()[0]
    connection.execute("DELETE FROM order_items WHERE book_id = 8")
    connection.execute("DELETE FROM books WHERE id = 8")
    after = connection.execute(
        "SELECT COUNT(*) FROM book_genres WHERE book_id = 8"
    ).fetchone()[0]
    print(f"  видалили книгу 8: зв'язків із жанрами було {before}, стало {after}")
    print("  це ON DELETE CASCADE — прибралось саме")
    connection.close()


def natural_vs_surrogate() -> None:
    """Природний ключ ламається, коли реальність змінюється."""
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("CREATE TABLE users (email TEXT PRIMARY KEY NOT NULL, name TEXT)")
    connection.execute(
        "CREATE TABLE posts (id INTEGER PRIMARY KEY, author_email TEXT NOT NULL "
        "REFERENCES users (email), title TEXT)"
    )
    connection.execute("INSERT INTO users VALUES ('igor@example.com', 'Ігор')")
    connection.execute("INSERT INTO posts (author_email, title) VALUES ('igor@example.com', 'Пост')")

    print("\n=== 5. Природний ключ (email) проти сурогатного (id) ===")
    try:
        connection.execute("UPDATE users SET email = 'igor.new@example.com'")
    except sqlite3.IntegrityError as error:
        print("  змінити email, на який посилаються:", error)
    print("  довелось би правити ВСІ таблиці, де він згадується")
    print("  із сурогатним id зміна пошти — це UPDATE одного поля")
    connection.close()


def main() -> None:
    """Проганяє всі приклади про ключі."""
    primary_key_guards()
    rowid_and_reuse()
    composite_key()
    foreign_key_rules()
    natural_vs_surrogate()


if __name__ == "__main__":
    main()
