"""Три аномалії ненормалізованої таблиці — на живих даних.

Запуск:
    python anomalies_demo.py
"""

import sqlite3

FLAT_SCHEMA = """
CREATE TABLE orders_flat (
    order_id       INTEGER,
    book_title     TEXT,
    customer_name  TEXT,
    customer_email TEXT,
    customer_city  TEXT,
    quantity       INTEGER
);
INSERT INTO orders_flat VALUES
    (1, 'Кобзар',         'Ігор',  'igor@example.com',  'Київ',  2),
    (1, 'Місто',          'Ігор',  'igor@example.com',  'Київ',  1),
    (2, 'Колгосп тварин', 'Ігор',  'igor@example.com',  'Київ',  1),
    (3, 'Лісова пісня',   'Олена', 'olena@example.com', 'Львів', 1);
"""


def redundancy(connection: sqlite3.Connection) -> None:
    """Надлишковість: одні й ті самі дані записані кілька разів."""
    rows = connection.execute(
        "SELECT customer_name, COUNT(*) AS разів FROM orders_flat GROUP BY customer_name"
    ).fetchall()
    print("=== Надлишковість ===")
    for row in rows:
        print(f"  дані клієнта {row['customer_name']} записані {row['разів']} раз(и)")


def update_anomaly(connection: sqlite3.Connection) -> None:
    """Аномалія оновлення: змінили пошту не скрізь — дані розійшлись."""
    connection.execute(
        "UPDATE orders_flat SET customer_email = 'igor.new@example.com' "
        "WHERE customer_name = 'Ігор' AND order_id = 1"
    )
    rows = connection.execute(
        "SELECT DISTINCT customer_email FROM orders_flat WHERE customer_name = 'Ігор'"
    ).fetchall()
    print("\n=== Аномалія оновлення ===")
    print("  у однієї людини тепер пошт:", len(rows))
    for row in rows:
        print("   ", row["customer_email"])


def delete_anomaly(connection: sqlite3.Connection) -> None:
    """Аномалія видалення: прибрали замовлення — втратили клієнта."""
    connection.execute("DELETE FROM orders_flat WHERE order_id = 3")
    left = connection.execute(
        "SELECT COUNT(*) AS n FROM orders_flat WHERE customer_name = 'Олена'"
    ).fetchone()
    print("\n=== Аномалія видалення ===")
    print("  видалили одне замовлення — рядків про Олену лишилось:", left["n"])
    print("  разом із замовленням зникла й сама клієнтка")


def insert_anomaly(connection: sqlite3.Connection) -> None:
    """Аномалія вставки: клієнта без замовлення нікуди записати."""
    connection.execute(
        "INSERT INTO orders_flat VALUES (NULL, NULL, 'Софія', 'sofia@example.com', NULL, NULL)"
    )
    row = connection.execute(
        "SELECT * FROM orders_flat WHERE customer_name = 'Софія'"
    ).fetchone()
    print("\n=== Аномалія вставки ===")
    print("  щоб зберегти клієнтку без замовлення, довелось писати NULL:")
    print("  ", dict(row))


def main() -> None:
    """Створює плоску таблицю і показує на ній усі три аномалії."""
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(FLAT_SCHEMA)
    redundancy(connection)
    update_anomaly(connection)
    delete_anomaly(connection)
    insert_anomaly(connection)
    print("\nВисновок: усі три біди лікуються однаково — розкласти дані")
    print("по таблицях так, щоб кожен факт зберігався рівно в одному місці.")
    connection.close()


if __name__ == "__main__":
    main()
