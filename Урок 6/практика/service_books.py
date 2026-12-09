"""Мікросервіс книг: знає лише про книги, порт 5001."""

from flask import Flask, abort, jsonify

app = Flask(__name__)

books: dict[int, dict[str, str | int | float]] = {
    1: {"id": 1, "title": "Кобзар", "price": 250.0},
    2: {"id": 2, "title": "Лісова пісня", "price": 180.0},
}


@app.get("/books/<int:book_id>")
def get_book(book_id: int):
    """Повертає книгу за ідентифікатором."""
    book = books.get(book_id)
    if book is None:
        abort(404, description="Книгу не знайдено")
    return jsonify(book)


@app.get("/health")
def health():
    """Повідомляє, що сервіс живий."""
    return jsonify(service="books", status="ok")


if __name__ == "__main__":
    app.run(port=5001)
