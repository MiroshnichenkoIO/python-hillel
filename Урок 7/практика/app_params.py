"""Параметри маршруту й рядка запиту: конвертація та перевірка з анотацій.

Запуск:
    uvicorn app_params:app --reload

Спробувати:
    /books/1            -> 200
    /books/abc          -> 422, бо book_id оголошений як int
    /search?q=шев&limit=5
    /search?limit=999   -> 422, бо limit обмежений
"""

from enum import Enum
from typing import Annotated

from fastapi import FastAPI, Path, Query

app = FastAPI(title="Параметри")


class Genre(str, Enum):
    """Перелік допустимих жанрів — у документації стане списком."""

    POETRY = "poetry"
    PROSE = "prose"
    DRAMA = "drama"


@app.get("/books/{book_id}")
def get_book(book_id: int) -> dict[str, int | str]:
    """book_id узятий зі шляху: рядок з URL стає int або летить 422."""
    return {"id": book_id, "type": type(book_id).__name__}


@app.get("/books/{book_id}/chapters/{number}")
def get_chapter(
    book_id: Annotated[int, Path(ge=1, description="Номер книги")],
    number: Annotated[int, Path(ge=1, le=100)],
) -> dict[str, int]:
    """Path додає межі: 0 або 101 не пройдуть далі маршруту."""
    return {"book_id": book_id, "chapter": number}


@app.get("/search")
def search(
    q: Annotated[str | None, Query(min_length=2, max_length=50)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, object]:
    """Усе, чого немає у шляху, FastAPI шукає в рядку запиту."""
    return {"q": q, "limit": limit, "offset": offset}


@app.get("/genre/{genre}")
def by_genre(genre: Genre) -> dict[str, str]:
    """Enum обмежує значення: /genre/comedy дасть 422 зі списком дозволених."""
    return {"genre": genre.value}


@app.get("/tags")
def by_tags(tag: Annotated[list[str], Query()] = []) -> dict[str, list[str]]:
    """Один ключ кілька разів: /tags?tag=xix&tag=ukr -> список із двох."""
    return {"tags": tag}


@app.get("/flag")
def flag(only_free: bool = False) -> dict[str, bool]:
    """Булеве значення розуміє true/false, 1/0, yes/no, on/off."""
    return {"only_free": only_free}
