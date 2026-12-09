"""Jinja2: як Python передає дані в HTML."""

from datetime import datetime

from flask import Flask, render_template, request

app = Flask(__name__)

BOOKS = [
    {
        "title": "Кобзар",
        "author": "Шевченко",
        "genre": "поезія",
        "year": 1840,
        "price": 250.0,
        "description": "Збірка поезій, з якої починається нова українська література.",
    },
    {
        "title": "Лісова пісня",
        "author": "Українка",
        "genre": "поезія",
        "year": 1911,
        "price": 180.0,
        "description": "Драма-феєрія про Мавку та людський світ.",
    },
    {
        "title": "Тіні забутих предків",
        "author": "Коцюбинський",
        "genre": "проза",
        "year": 1911,
        "price": 195.5,
        "description": "Повість про гуцульське життя, кохання та звичаї.",
    },
]


@app.context_processor
def inject_now() -> dict[str, str]:
    """Додає час у кожен шаблон без повторення в кожній функції."""
    return {"now": datetime.now().strftime("%d.%m.%Y %H:%M")}


@app.get("/")
def catalog() -> str:
    """Показує каталог, за потреби відфільтрований за жанром."""
    genre = request.args.get("genre", "").strip()
    books = [book for book in BOOKS if book["genre"] == genre] if genre else BOOKS

    return render_template(
        "catalog.html",
        books=books,
        genre=genre,
        raw_html="<b>жирний текст</b>",
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
