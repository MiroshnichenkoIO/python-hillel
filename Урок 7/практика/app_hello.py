"""Найменший додаток на FastAPI: маршрут, тип відповіді, автодокументація.

Запуск:
    uvicorn app_hello:app --reload
Далі відкрити http://127.0.0.1:8000/ і http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI

app = FastAPI(
    title="Перший FastAPI",
    description="Демо уроку 7: що фреймворк робить за нас",
    version="1.0.0",
)


@app.get("/")
def index() -> dict[str, str]:
    """Повертає словник — FastAPI сам перетворює його на JSON."""
    return {"message": "Привіт, FastAPI!"}


@app.get("/health")
def health() -> dict[str, bool]:
    """Технічний маршрут: чи живий сервіс."""
    return {"ok": True}


@app.get("/books/{book_id}")
def get_book(book_id: int) -> dict[str, int | str]:
    """Анотація int — це вже і конвертація, і перевірка, і 422 при помилці."""
    return {"id": book_id, "title": f"Книга №{book_id}"}
