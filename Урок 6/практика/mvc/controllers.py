"""Controller: приймає запит, кличе модель, обирає представлення."""

from flask import Blueprint, jsonify, render_template, request

from .models import repository

books_bp = Blueprint("books", __name__)


@books_bp.get("/books")
def list_books():
    """Показує сторінку зі списком книг."""
    return render_template(
        "books.html",
        books=repository.all(),
        total=repository.total_price(),
    )


@books_bp.post("/books")
def add_book():
    """Додає книгу з даних форми і повертає оновлену сторінку."""
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "невідомий").strip()
    price = float(request.form.get("price", 0) or 0)

    error = "" if title else "Назва обов'язкова"
    if not error:
        repository.add(title, author, price)

    return render_template(
        "books.html",
        books=repository.all(),
        total=repository.total_price(),
        error=error,
    )


@books_bp.get("/api/books")
def api_books():
    """Ті самі дані моделі, але у форматі JSON."""
    return jsonify([book.to_dict() for book in repository.all()])
