"""LIMIT і OFFSET: посторінковий вивід і його пастки.

Запуск:
    python pagination_demo.py
"""

import sqlite3
import time

from db import memory_database

ROWS = 300_000


def pages_by_hand(connection: sqlite3.Connection) -> None:
    """Класична пагінація: сторінка = LIMIT, пропуск = OFFSET."""
    print("=== 1. Сторінки по 3 книги ===")
    per_page = 3
    for page in (1, 2, 3):
        offset = (page - 1) * per_page
        rows = connection.execute(
            "SELECT title, price FROM books ORDER BY price DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        ).fetchall()
        print(f"  сторінка {page} (LIMIT {per_page} OFFSET {offset}):")
        for row in rows:
            print(f"    {row['title']:<28} {row['price']}")


def order_matters(connection: sqlite3.Connection) -> None:
    """LIMIT без ORDER BY не гарантує нічого."""
    print("\n=== 2. LIMIT без ORDER BY ===")
    first = connection.execute("SELECT title FROM books LIMIT 3").fetchall()
    print("  зараз повернулось:", [row["title"] for row in first])
    print("  але порядок не обіцяний: база вільна віддати будь-які три рядки")
    print("  правило: LIMIT завжди разом з ORDER BY")


def unstable_paging(connection: sqlite3.Connection) -> None:
    """Дані змінились між сторінками — рядок побачили двічі."""
    print("\n=== 3. Що буде, якщо між сторінками щось вставили ===")
    page1 = connection.execute(
        "SELECT title FROM books ORDER BY price DESC LIMIT 3 OFFSET 0"
    ).fetchall()
    print("  сторінка 1:", [row["title"] for row in page1])

    connection.execute(
        "INSERT INTO books (title, author_id, year, price, stock) "
        "VALUES ('Дуже дорога книга', 1, 2020, 999.0, 1)"
    )

    page2 = connection.execute(
        "SELECT title FROM books ORDER BY price DESC LIMIT 3 OFFSET 3"
    ).fetchall()
    print("  сторінка 2:", [row["title"] for row in page2])
    print("  'Місто' було на першій сторінці й приїхало на другу:")
    print("  користувач побачив його двічі, а щось інше не побачив зовсім")
    connection.execute("DELETE FROM books WHERE title = 'Дуже дорога книга'")


def offset_is_slow() -> None:
    """OFFSET не пропускає рядки — він їх читає і викидає."""
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE logs (id INTEGER PRIMARY KEY, text TEXT)")
    connection.executemany(
        "INSERT INTO logs (text) VALUES (?)",
        ((f"рядок {number}",) for number in range(ROWS)),
    )
    connection.commit()

    print(f"\n=== 4. Ціна великого OFFSET ({ROWS} рядків) ===")
    for offset in (0, 1_000, 50_000, 290_000):
        started = time.perf_counter()
        for _ in range(50):
            connection.execute(
                "SELECT id FROM logs ORDER BY id LIMIT 10 OFFSET ?", (offset,)
            ).fetchall()
        elapsed = time.perf_counter() - started
        print(f"  OFFSET {offset:<7} 50 запитів: {elapsed:.3f} с")

    print("\n  те саме через keyset-пагінацію (WHERE id > останній):")
    started = time.perf_counter()
    for _ in range(50):
        connection.execute(
            "SELECT id FROM logs WHERE id > ? ORDER BY id LIMIT 10", (290_000,)
        ).fetchall()
    print(f"  замість OFFSET 290000: {time.perf_counter() - started:.3f} с")
    connection.close()


def keyset(connection: sqlite3.Connection) -> None:
    """Гортання «далі» без OFFSET: запам'ятовуємо останній id."""
    print("\n=== 5. Keyset: гортаємо книги по 3 ===")
    last_id = 0
    for page in (1, 2, 3):
        rows = connection.execute(
            "SELECT id, title FROM books WHERE id > ? ORDER BY id LIMIT 3",
            (last_id,),
        ).fetchall()
        if not rows:
            break
        print(f"  сторінка {page}:", [row["title"] for row in rows])
        last_id = rows[-1]["id"]
    print("  курсор для наступного запиту:", last_id)


def total_count(connection: sqlite3.Connection) -> None:
    """Скільки всього сторінок — окремий запит."""
    total = connection.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    per_page = 3
    print("\n=== 6. Скільки всього ===")
    print(f"  рядків: {total}, по {per_page} на сторінку -> "
          f"сторінок: {-(-total // per_page)}")
    print("  LIMIT сам про загальну кількість не знає — рахують окремо")


def main() -> None:
    """Проганяє всі приклади про LIMIT/OFFSET."""
    connection = memory_database()
    pages_by_hand(connection)
    order_matters(connection)
    unstable_paging(connection)
    offset_is_slow()
    keyset(connection)
    total_count(connection)
    connection.close()


if __name__ == "__main__":
    main()
