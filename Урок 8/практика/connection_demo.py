"""З'єднання з SQLite: що таке connection, cursor і чому це різні речі.

Запуск:
    python connection_demo.py
"""

import sqlite3
import threading
from contextlib import closing
from pathlib import Path

BASE_DIR = Path(__file__).parent
DEMO_DB = BASE_DIR / "connection_demo.db"


def create_and_connect() -> None:
    """connect() відкриває файл, а якщо його немає — створює."""
    DEMO_DB.unlink(missing_ok=True)
    print("=== 1. connect() ===")
    print("  файл існує до connect:", DEMO_DB.exists())

    connection = sqlite3.connect(DEMO_DB)
    print("  файл існує після connect:", DEMO_DB.exists())
    print("  розмір поки що:", DEMO_DB.stat().st_size, "байтів")

    connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT)")
    connection.commit()
    print("  розмір після CREATE TABLE:", DEMO_DB.stat().st_size, "байтів")
    connection.close()

    print("  тип об'єкта:", type(sqlite3.connect(":memory:")).__name__)


def connection_and_cursor() -> None:
    """Connection — з'єднання, Cursor — вказівник на результат."""
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)")
    connection.executemany(
        "INSERT INTO t (name) VALUES (?)", [("а",), ("б",), ("в",)]
    )

    print("\n=== 2. Connection і Cursor ===")
    cursor = connection.execute("SELECT * FROM t")
    print("  connection.execute повернув:", type(cursor).__name__)

    own = connection.cursor()
    own.execute("SELECT COUNT(*) FROM t")
    print("  явний курсор:", type(own).__name__, "->", own.fetchone())

    print("  курсор — одноразовий: перший fetchall забирає все")
    cursor2 = connection.execute("SELECT name FROM t")
    print("   ", cursor2.fetchall())
    print("   ", cursor2.fetchall(), "<- другий раз уже порожньо")

    print("  по курсору можна просто йти циклом:")
    for row in connection.execute("SELECT id, name FROM t"):
        print("    ", row)
    connection.close()


def commit_matters() -> None:
    """Без commit() зміни не бачить навіть сусіднє з'єднання."""
    DEMO_DB.unlink(missing_ok=True)
    writer = sqlite3.connect(DEMO_DB)
    writer.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT)")
    writer.commit()

    print("\n=== 3. Навіщо commit() ===")
    writer.execute("INSERT INTO notes (text) VALUES ('без коміту')")
    print("  у своєму з'єднанні видно:", writer.execute("SELECT COUNT(*) FROM notes").fetchone()[0])

    reader = sqlite3.connect(DEMO_DB)
    print("  у сусідньому з'єднанні:", reader.execute("SELECT COUNT(*) FROM notes").fetchone()[0])

    writer.commit()
    print("  після commit() сусід бачить:", reader.execute("SELECT COUNT(*) FROM notes").fetchone()[0])

    print("  connection.in_transaction:", writer.in_transaction)
    print("  всього змінених рядків за сесію:", writer.total_changes)
    reader.close()
    writer.close()


def with_is_not_close() -> None:
    """Найпоширеніша пастка: with connection НЕ закриває з'єднання."""
    DEMO_DB.unlink(missing_ok=True)
    connection = sqlite3.connect(DEMO_DB)
    connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT)")
    connection.commit()

    print("\n=== 4. with connection — це транзакція, а не закриття ===")
    with connection:
        connection.execute("INSERT INTO notes (text) VALUES ('перший')")
    print("  після виходу з with коміт зроблено:",
          connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0])

    try:
        with connection:
            connection.execute("INSERT INTO notes (text) VALUES ('другий')")
            raise ValueError("щось пішло не так")
    except ValueError as error:
        print("  виняток усередині with:", error)
    print("  рядків лишилось:",
          connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0],
          "— другий відкотився")

    connection.execute("SELECT 1")
    print("  з'єднання досі живе:", True)
    connection.close()

    print("  щоб точно закрити, беруть contextlib.closing:")
    with closing(sqlite3.connect(DEMO_DB)) as safe:
        print("   ", safe.execute("SELECT COUNT(*) FROM notes").fetchone()[0], "рядків")
    try:
        safe.execute("SELECT 1")
    except sqlite3.ProgrammingError as error:
        print("   ", error)


def row_factories() -> None:
    """Що саме повертає fetchone: кортеж, Row чи словник."""
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE t (id INTEGER, name TEXT)")
    connection.execute("INSERT INTO t VALUES (1, 'Кобзар')")

    print("\n=== 5. row_factory ===")
    print("  за замовчуванням:", connection.execute("SELECT * FROM t").fetchone())

    connection.row_factory = sqlite3.Row
    row = connection.execute("SELECT * FROM t").fetchone()
    print("  sqlite3.Row:", tuple(row), "-> row['name'] =", row["name"])
    print("  імена стовпців:", row.keys())

    connection.row_factory = lambda cursor, values: {
        column[0]: value for column, value in zip(cursor.description, values)
    }
    print("  свій factory:", connection.execute("SELECT * FROM t").fetchone())
    connection.close()


def locking() -> None:
    """Два з'єднання одночасно: 'database is locked'."""
    DEMO_DB.unlink(missing_ok=True)
    first = sqlite3.connect(DEMO_DB)
    first.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT)")
    first.commit()

    print("\n=== 6. Блокування ===")
    first.execute("BEGIN IMMEDIATE")
    first.execute("INSERT INTO notes (text) VALUES ('пишу і не відпускаю')")

    second = sqlite3.connect(DEMO_DB, timeout=0.5)
    try:
        second.execute("INSERT INTO notes (text) VALUES ('а я теж хочу')")
        second.commit()
    except sqlite3.OperationalError as error:
        print("  друге з'єднання чекало 0.5 с і здалось:", error)
        second.rollback()

    print("  читати при цьому можна, але старий стан:",
          second.execute("SELECT COUNT(*) FROM notes").fetchone()[0], "рядків")
    second.rollback()

    first.commit()
    second.execute("INSERT INTO notes (text) VALUES ('тепер вдалося')")
    second.commit()
    print("  після commit першого другий записав, разом:",
          second.execute("SELECT COUNT(*) FROM notes").fetchone()[0])
    first.close()
    second.close()


def threads() -> None:
    """З'єднання прив'язане до потоку, у якому створене."""
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE t (id INTEGER)")
    result: list[str] = []

    def worker() -> None:
        try:
            connection.execute("INSERT INTO t VALUES (1)")
        except sqlite3.ProgrammingError as error:
            result.append(str(error).split(".")[0])

    print("\n=== 7. Потоки ===")
    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()
    print("  з чужого потоку:", result[0] if result else "пройшло")
    print("  лікується або своїм з'єднанням на потік,")
    print("  або connect(..., check_same_thread=False) з власним замком")
    connection.close()


def main() -> None:
    """Проганяє всі приклади про з'єднання."""
    create_and_connect()
    connection_and_cursor()
    commit_matters()
    with_is_not_close()
    row_factories()
    locking()
    threads()
    DEMO_DB.unlink(missing_ok=True)
    print("\nТимчасовий файл прибрано.")


if __name__ == "__main__":
    main()
