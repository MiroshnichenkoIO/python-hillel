"""Мікросервіс замовлень: не має книг, питає їх у сусіда, порт 5002."""

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

BOOKS_SERVICE = "http://127.0.0.1:5001"
TIMEOUT = 2

orders: list[dict[str, str | int | float]] = []


@app.post("/orders")
def create_order():
    """Створює замовлення, уточнивши ціну в сервісі книг."""
    data = request.get_json(silent=True) or {}
    book_id = data.get("book_id")
    quantity = data.get("quantity", 1)

    try:
        response = requests.get(f"{BOOKS_SERVICE}/books/{book_id}", timeout=TIMEOUT)
    except requests.RequestException:
        return jsonify(error="books service unavailable"), 503

    if response.status_code == 404:
        return jsonify(error="book not found"), 404

    book = response.json()
    order = {
        "id": len(orders) + 1,
        "title": book["title"],
        "quantity": quantity,
        "total": book["price"] * quantity,
    }
    orders.append(order)
    return jsonify(order), 201


@app.get("/orders")
def list_orders():
    """Повертає всі замовлення."""
    return jsonify(orders)


@app.get("/health")
def health():
    """Повідомляє, що сервіс живий."""
    return jsonify(service="orders", status="ok")


if __name__ == "__main__":
    app.run(port=5002)
