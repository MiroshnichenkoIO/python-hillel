"""Повний CRUD книг на FastAPI — той самий API, що на уроці 6 писали на Flask.

Запуск:
    uvicorn app_books:app --reload
Документація:
    http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, Field

app = FastAPI(title="Бібліотека", version="2.0.0")


class BookIn(BaseModel):
    """Дані, які надсилає клієнт при створенні або заміні."""

    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=120)
    year: int = Field(ge=1450, le=2100)


class BookPatch(BaseModel):
    """Часткова зміна: усі поля необов'язкові."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    author: str | None = Field(default=None, min_length=1, max_length=120)
    year: int | None = Field(default=None, ge=1450, le=2100)


class Book(BookIn):
    """Те, що віддає сервер: дані клієнта плюс ідентифікатор."""

    id: int


books: dict[int, Book] = {
    1: Book(id=1, title="Кобзар", author="Шевченко", year=1840),
    2: Book(id=2, title="Тіні забутих предків", author="Коцюбинський", year=1911),
}
next_id = 3


def get_or_404(book_id: int) -> Book:
    """Спільна перевірка для трьох маршрутів."""
    book = books.get(book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")
    return book


@app.get("/api/books", response_model=list[Book], tags=["books"])
def list_books(author: str | None = None) -> list[Book]:
    """Колекція книг, за бажанням відфільтрована за автором."""
    if author is None:
        return list(books.values())
    return [book for book in books.values() if book.author == author]


@app.get("/api/books/{book_id}", response_model=Book, tags=["books"])
def get_book(book_id: int) -> Book:
    """Одна книга або 404."""
    return get_or_404(book_id)


@app.post(
    "/api/books",
    response_model=Book,
    status_code=status.HTTP_201_CREATED,
    tags=["books"],
)
def create_book(payload: BookIn, response: Response) -> Book:
    """Створює книгу і повертає її з кодом 201 та заголовком Location."""
    global next_id

    book = Book(id=next_id, **payload.model_dump())
    books[book.id] = book
    next_id += 1

    response.headers["Location"] = f"/api/books/{book.id}"
    return book


@app.put("/api/books/{book_id}", response_model=Book, tags=["books"])
def replace_book(book_id: int, payload: BookIn) -> Book:
    """Замінює книгу цілком — усі поля обов'язкові."""
    get_or_404(book_id)

    book = Book(id=book_id, **payload.model_dump())
    books[book_id] = book
    return book


@app.patch("/api/books/{book_id}", response_model=Book, tags=["books"])
def update_book(book_id: int, payload: BookPatch) -> Book:
    """Змінює лише передані поля: exclude_unset відрізняє None від «не слали»."""
    book = get_or_404(book_id)

    updated = book.model_copy(update=payload.model_dump(exclude_unset=True))
    books[book_id] = updated
    return updated


@app.delete(
    "/api/books/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["books"],
)
def delete_book(book_id: int) -> None:
    """Видаляє книгу і не повертає тіла."""
    get_or_404(book_id)
    del books[book_id]
