"""Один і той самий маршрут на Flask і на FastAPI — рядок у рядок.

Запускати нема чого: файл читають очима. Обидва додатки лежать поруч,
щоб побачити, скільки роботи забирає анотація типу.
"""

from flask import Flask, abort, jsonify, request
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# --- Flask ------------------------------------------------------------------

flask_app = Flask(__name__)


@flask_app.post("/books")
def flask_create_book():
    """Перевірки пишемо руками: є поле, той тип, той діапазон."""
    data = request.get_json(silent=True) or {}

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        abort(400, description="title обов'язковий рядок")

    year = data.get("year")
    if not isinstance(year, int):
        abort(400, description="year має бути цілим числом")
    if not 1450 <= year <= 2100:
        abort(400, description="year поза допустимим діапазоном")

    return jsonify(title=title, year=year), 201


@flask_app.get("/books/<int:book_id>")
def flask_get_book(book_id: int):
    """Конвертер <int:...> у маршруті — єдина автоматична перевірка."""
    if book_id != 1:
        abort(404, description="Книгу не знайдено")
    return jsonify(id=book_id, title="Кобзар", year=1840)


# --- FastAPI ----------------------------------------------------------------

fastapi_app = FastAPI()


class BookIn(BaseModel):
    """Схема тіла запиту: опис даних замість ланцюжка if."""

    title: str = Field(min_length=1)
    year: int = Field(ge=1450, le=2100)


@fastapi_app.post("/books", status_code=201)
def fastapi_create_book(book: BookIn) -> BookIn:
    """Усі перевірки вище зробила схема; сюди приходить готовий об'єкт."""
    return book


@fastapi_app.get("/books/{book_id}")
def fastapi_get_book(book_id: int) -> dict[str, int | str]:
    """Те саме, але 422 з поясненням прилітає без жодного рядка від нас."""
    if book_id != 1:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")
    return {"id": book_id, "title": "Кобзар", "year": 1840}
