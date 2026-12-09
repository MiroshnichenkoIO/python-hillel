"""Спільні дрібниці для всіх прикладів уроку: створити базу і показати таблицю.

Використання з інших файлів:
    from db import build_database, show
"""

import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "shop.db"


def build_database(path: Path = DB_PATH) -> sqlite3.Connection:
    """Створює базу з нуля за скриптами 01_schema.sql і 02_seed.sql."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    # None = автокоміт: тоді BEGIN/COMMIT у скриптах працюють як написано.
    connection.isolation_level = None
    connection.execute("PRAGMA foreign_keys = ON")
    for name in ("01_schema.sql", "02_seed.sql"):
        connection.executescript((BASE_DIR / name).read_text(encoding="utf-8"))
    connection.commit()
    return connection


def memory_database() -> sqlite3.Connection:
    """Та сама база, але в оперативній пам'яті — зникає після виходу."""
    return build_database(Path(":memory:"))


def show(connection: sqlite3.Connection, sql: str, title: str = "") -> None:
    """Виконує запит і друкує результат таблицею з рамкою."""
    rows = connection.execute(sql).fetchall()
    if title:
        print(f"\n=== {title} ===")
    if not rows:
        print("(порожньо)")
        return

    headers = rows[0].keys()
    widths = [
        max(len(str(header)), *(len(str(row[header])) for row in rows))
        for header in headers
    ]
    line = "  ".join(str(h).ljust(w) for h, w in zip(headers, widths))
    print(line)
    print("-" * len(line))
    for row in rows:
        print("  ".join(str(row[h]).ljust(w) for h, w in zip(headers, widths)))


def run_script(connection: sqlite3.Connection, filename: str) -> None:
    """Проганяє .sql-файл, друкуючи кожен запит і його результат."""
    text = (BASE_DIR / filename).read_text(encoding="utf-8")
    for block in text.split(";"):
        query = block.strip()
        if not query or query.startswith("--") and "SELECT" not in query.upper():
            continue
        print(f"\n>>> {query}")
        show(connection, query)
