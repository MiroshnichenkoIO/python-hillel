"""Проганяє .sql-файл по базі й друкує результат кожного запиту.

Запуск:
    python run_sql.py 03_select.sql
    python run_sql.py 05_join.sql
    python run_sql.py            # без аргументу — усі файли з запитами
"""

import sys
from pathlib import Path

from db import BASE_DIR, memory_database, show

QUERY_FILES = (
    "03_select.sql",
    "04_aggregate.sql",
    "05_join.sql",
    "06_subquery.sql",
    "07_change.sql",
)


def strip_comments(block: str) -> str:
    """Прибирає рядки-коментарі, щоб у заголовку лишився тільки запит."""
    lines = [line for line in block.splitlines() if not line.strip().startswith("--")]
    return "\n".join(lines).strip()


def run_file(filename: str) -> None:
    """Виконує кожен запит файлу окремо: SELECT друкує, решту просто виконує."""
    connection = memory_database()
    print(f"\n{'#' * 70}\n# {filename}\n{'#' * 70}")
    text = (BASE_DIR / filename).read_text(encoding="utf-8")
    for raw_block in text.split(";"):
        query = strip_comments(raw_block)
        if not query:
            continue
        print(f"\n>>> {query}")
        if query.upper().startswith(("SELECT", "WITH")) or "RETURNING" in query.upper():
            show(connection, query)
        else:
            connection.execute(query)
    connection.close()


def main() -> None:
    """Один файл з аргументу командного рядка або всі одразу."""
    files = sys.argv[1:] or list(QUERY_FILES)
    for filename in files:
        if not (BASE_DIR / filename).exists():
            print(f"Немає файлу {filename}")
            continue
        run_file(Path(filename).name)


if __name__ == "__main__":
    main()
