"""REST API для списка книг: ресурс, коллекция и пять методов."""

from flask import Flask, abort, jsonify, request

app = Flask(__name__)

books: dict[int, dict[str, str | int]] = {
    1: {"id": 1, "title": "Кобзар", "author": "Шевченко", "year": 1840},
    2: {"id": 2, "title": "Тіні забутих предків", "author": "Коцюбинський", "year": 1911},
}
next_id = 3


@app.get("/api/books")
def list_books():
    """Повертає колекцію книг."""
    return jsonify(list(books.values()))


@app.get("/api/books/<int:book_id>")
def get_book(book_id: int):
    """Повертає одну книгу або 404."""
    book = books.get(book_id)
    if book is None:
        abort(404, description="Книгу не знайдено")
    return jsonify(book)


@app.post("/api/books")
def create_book():
    """Створює книгу і повертає її з кодом 201."""
    global next_id
    data = request.get_json(silent=True) or {}
    if "title" not in data:
        abort(400, description="Поле title обов'язкове")

    book = {
        "id": next_id,
        "title": data["title"],
        "author": data.get("author", "невідомий"),
        "year": data.get("year", 0),
    }
    books[next_id] = book
    next_id += 1
    return jsonify(book), 201, {"Location": f"/api/books/{book['id']}"}


@app.put("/api/books/<int:book_id>")
def replace_book(book_id: int):
    """Замінює книгу цілком."""
    if book_id not in books:
        abort(404, description="Книгу не знайдено")

    data = request.get_json(silent=True) or {}
    if "title" not in data:
        abort(400, description="Поле title обов'язкове")

    book = {
        "id": book_id,
        "title": data["title"],
        "author": data.get("author", "невідомий"),
        "year": data.get("year", 0),
    }
    books[book_id] = book
    return jsonify(book)


@app.patch("/api/books/<int:book_id>")
def update_book(book_id: int):
    """Змінює окремі поля книги."""
    book = books.get(book_id)
    if book is None:
        abort(404, description="Книгу не знайдено")

    data = request.get_json(silent=True) or {}
    for field in ("title", "author", "year"):
        if field in data:
            book[field] = data[field]
    return jsonify(book)


@app.delete("/api/books/<int:book_id>")
def delete_book(book_id: int):
    """Видаляє книгу і повертає порожню відповідь 204."""
    if book_id not in books:
        abort(404, description="Книгу не знайдено")

    del books[book_id]
    return "", 204


@app.errorhandler(404)
def not_found(error):
    """Віддає помилку 404 у форматі JSON, а не HTML."""
    return jsonify(error="not found", message=error.description), 404


@app.errorhandler(400)
def bad_request(error):
    """Віддає помилку 400 у форматі JSON."""
    return jsonify(error="bad request", message=error.description), 400


if __name__ == "__main__":
    app.run(debug=True, port=5000)
