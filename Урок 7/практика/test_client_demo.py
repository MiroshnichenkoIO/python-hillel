"""Прогін усіх маршрутів без сервера: TestClient сам піднімає застосунок.

Запуск із папки «практика»:
    python test_client_demo.py
"""

from typing import Any

from fastapi.testclient import TestClient

import app_books
import app_errors
import app_params
from shop_api.main import app as shop_app


def show(title: str, response: Any) -> None:
    """Друкує статус і тіло відповіді одним рядком."""
    body = response.text if response.text else "<порожньо>"
    if len(body) > 160:
        body = body[:157] + "..."
    print(f"{title:<42} {response.status_code}  {body}")


def demo_params() -> None:
    """Що робить анотація типу з параметрами."""
    print("\n--- app_params ---")
    client = TestClient(app_params.app)

    show("GET /books/7", client.get("/books/7"))
    show("GET /books/abc (не число)", client.get("/books/abc"))
    show("GET /search?q=ше&limit=5", client.get("/search?q=ше&limit=5"))
    show("GET /search?limit=999", client.get("/search?limit=999"))
    show("GET /genre/poetry", client.get("/genre/poetry"))
    show("GET /genre/comedy", client.get("/genre/comedy"))
    show("GET /tags?tag=xix&tag=ukr", client.get("/tags?tag=xix&tag=ukr"))
    show("GET /flag?only_free=yes", client.get("/flag?only_free=yes"))


def demo_books() -> None:
    """CRUD цілком: створення, читання, зміна, видалення."""
    print("\n--- app_books ---")
    client = TestClient(app_books.app)

    show("GET /api/books", client.get("/api/books"))
    show("GET /api/books/1", client.get("/api/books/1"))
    show("GET /api/books/99", client.get("/api/books/99"))

    new_book = {"title": "Місто", "author": "Підмогильний", "year": 1928}
    created = client.post("/api/books", json=new_book)
    show("POST /api/books", created)
    print(f"{'  Location':<42} {created.headers.get('location')}")

    book_id = created.json()["id"]
    show(
        "PATCH /api/books (тільки year)",
        client.patch(f"/api/books/{book_id}", json={"year": 1929}),
    )
    show(
        "PUT без обов'язкових полів",
        client.put(f"/api/books/{book_id}", json={"title": "Місто"}),
    )
    show(
        "POST з роком 999",
        client.post("/api/books", json={"title": "X", "author": "Y", "year": 999}),
    )
    show("DELETE /api/books", client.delete(f"/api/books/{book_id}"))
    show("GET після видалення", client.get(f"/api/books/{book_id}"))


def demo_errors() -> None:
    """Власні обробники помилок."""
    print("\n--- app_errors ---")
    client = TestClient(app_errors.app, raise_server_exceptions=False)

    show("GET /books/2 (404)", client.get("/books/2"))
    show(
        "POST /orders (доменний 409)",
        client.post("/orders", json={"title": "Кобзар", "quantity": 5}),
    )
    show(
        "POST /orders (свій 422)",
        client.post("/orders", json={"title": "", "quantity": 0}),
    )
    show("GET /boom (500)", client.get("/boom"))


def demo_shop() -> None:
    """Пакет із роутерами, middleware і lifespan."""
    print("\n--- shop_api ---")

    with TestClient(shop_app) as client:
        root = client.get("/")
        show("GET /", root)
        print(f"{'  X-Process-Time':<42} {root.headers.get('x-process-time')}")

        show(
            "GET /api/products?in_stock=true",
            client.get("/api/products?in_stock=true"),
        )
        show(
            "POST /api/orders (є на складі)",
            client.post("/api/orders", json={"product_id": 1, "quantity": 2}),
        )
        show(
            "POST /api/orders (не вистачає)",
            client.post("/api/orders", json={"product_id": 3, "quantity": 1}),
        )
        show("GET /api/orders", client.get("/api/orders"))


if __name__ == "__main__":
    demo_params()
    demo_books()
    demo_errors()
    demo_shop()
