"""Індекс: як база шукає до нього і після нього.

Запуск:
    python indexes_demo.py
"""

import random
import sqlite3
import time

ROWS = 300_000
CITIES = ("Київ", "Львів", "Одеса", "Харків", "Дніпро")


def fill(connection: sqlite3.Connection) -> None:
    """Створює таблицю на 300 000 рядків."""
    connection.execute(
        "CREATE TABLE clients (id INTEGER PRIMARY KEY, email TEXT, city TEXT)"
    )
    connection.executemany(
        "INSERT INTO clients (email, city) VALUES (?, ?)",
        (
            (f"user{number}@example.com", random.choice(CITIES))
            for number in range(ROWS)
        ),
    )
    connection.commit()


def measure(connection: sqlite3.Connection, label: str) -> None:
    """Друкує план запиту і час 200 пошуків за поштою."""
    sql = "SELECT id FROM clients WHERE email = ?"
    plan = connection.execute(f"EXPLAIN QUERY PLAN {sql}", ("user1@example.com",))
    print(f"\n--- {label} ---")
    for row in plan.fetchall():
        print("  план:", row[-1])

    started = time.perf_counter()
    for _ in range(200):
        target = f"user{random.randrange(ROWS)}@example.com"
        connection.execute(sql, (target,)).fetchone()
    elapsed = time.perf_counter() - started
    print(f"  200 пошуків: {elapsed:.3f} с")


def main() -> None:
    """Порівнює пошук без індексу і з індексом."""
    connection = sqlite3.connect(":memory:")
    fill(connection)
    print(f"У таблиці {ROWS} рядків")

    measure(connection, "без індексу")
    connection.execute("CREATE INDEX idx_clients_email ON clients (email)")
    measure(connection, "з індексом на email")

    print("\nІндекс — це відсортований покажчик: замість перегляду всіх рядків")
    print("база стрибає одразу в потрібне місце. Платимо місцем на диску")
    print("і сповільненням INSERT/UPDATE, бо покажчик теж треба оновлювати.")
    connection.close()


if __name__ == "__main__":
    main()
