"""Сховище даних зсередини: що таке файл бази і з чого він складається.

Запуск:
    python storage_demo.py
"""

import sqlite3
from pathlib import Path

from db import BASE_DIR, build_database

DB_FILE = BASE_DIR / "storage_demo.db"


def file_header(path: Path) -> None:
    """Перші 16 байтів файлу — підпис формату."""
    header = path.read_bytes()[:16]
    print("=== 1. Файл на диску ===")
    print(f"  шлях:   {path.name}")
    print(f"  розмір: {path.stat().st_size} байтів")
    print(f"  перші 16 байтів: {header!r}")


def pages(connection: sqlite3.Connection) -> None:
    """База ділиться на сторінки однакового розміру."""
    page_size = connection.execute("PRAGMA page_size").fetchone()[0]
    page_count = connection.execute("PRAGMA page_count").fetchone()[0]
    freelist = connection.execute("PRAGMA freelist_count").fetchone()[0]
    print("\n=== 2. Сторінки ===")
    print(f"  розмір сторінки: {page_size} байтів")
    print(f"  сторінок усього: {page_count}")
    print(f"  вільних:         {freelist}")
    print(f"  {page_size} x {page_count} = {page_size * page_count} байтів")


def catalog(connection: sqlite3.Connection) -> None:
    """sqlite_master — таблиця, у якій база зберігає опис самої себе."""
    rows = connection.execute(
        "SELECT type, name, tbl_name FROM sqlite_master ORDER BY type, name"
    ).fetchall()
    print("\n=== 3. Каталог: sqlite_master ===")
    for row in rows:
        print(f"  {row['type']:<7} {row['name']:<28} -> {row['tbl_name']}")


def table_structure(connection: sqlite3.Connection, table: str) -> None:
    """PRAGMA table_info — структура таблиці стовпець за стовпцем."""
    print(f"\n=== 4. Структура таблиці {table} ===")
    print("  cid  name       type     not_null  default  pk")
    for row in connection.execute(f"PRAGMA table_info({table})"):
        print(
            f"  {row['cid']:<4} {row['name']:<10} {row['type']:<8} "
            f"{row['notnull']:<9} {str(row['dflt_value']):<8} {row['pk']}"
        )

    print(f"\n  індекси на {table}:")
    for row in connection.execute(f"PRAGMA index_list({table})"):
        origin = {"pk": "первинний ключ", "u": "UNIQUE", "c": "CREATE INDEX"}
        print(f"    {row['name']:<28} {origin.get(row['origin'], row['origin'])}")

    print(f"\n  зовнішні ключі {table}:")
    for row in connection.execute(f"PRAGMA foreign_key_list({table})"):
        print(f"    {row['from']} -> {row['table']}.{row['to']}  ON DELETE {row['on_delete']}")


def growth(connection: sqlite3.Connection) -> None:
    """Дані ростуть — файл росте сторінками, а не байтами."""
    print("\n=== 5. Як росте файл ===")
    connection.execute("CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY, text TEXT)")
    for step in (0, 1_000, 10_000, 50_000):
        if step:
            connection.executemany(
                "INSERT INTO logs (text) VALUES (?)",
                ((f"рядок номер {number}",) for number in range(step)),
            )
            connection.commit()
        count = connection.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
        page_count = connection.execute("PRAGMA page_count").fetchone()[0]
        print(f"  рядків: {count:<7} сторінок: {page_count}")


def main() -> None:
    """Створює справжній файл бази і показує його будову."""
    DB_FILE.unlink(missing_ok=True)
    connection = build_database(DB_FILE)

    file_header(DB_FILE)
    pages(connection)
    catalog(connection)
    table_structure(connection, "books")
    growth(connection)

    connection.close()
    print(f"\nФайл лишився на диску: {DB_FILE}")
    print("Його можна відкрити переглядачем SQLite або командою sqlite3.")


if __name__ == "__main__":
    main()
