"""Помилки: HTTPException, власні винятки та формат 422 від Pydantic.

Запуск:
    uvicorn app_errors:app --reload
"""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Помилки")


class OutOfStock(Exception):
    """Власний виняток предметної області."""

    def __init__(self, title: str) -> None:
        self.title = title


class Order(BaseModel):
    """Модель, на якій зручно ловити 422."""

    title: str = Field(min_length=1)
    quantity: int = Field(ge=1, le=100)


@app.exception_handler(OutOfStock)
async def out_of_stock_handler(request: Request, exc: OutOfStock) -> JSONResponse:
    """Перетворює доменний виняток на охайну HTTP-відповідь."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"error": "out_of_stock", "title": exc.title},
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Свій формат для 422: залишаємо тільки поле та повідомлення."""
    problems = [
        {"field": ".".join(str(part) for part in error["loc"][1:]), "msg": error["msg"]}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=jsonable_encoder({"error": "validation_failed", "problems": problems}),
    )


@app.get("/books/{book_id}")
def get_book(book_id: int) -> dict[str, int]:
    """Класичний 404 із власним заголовком у відповіді."""
    if book_id != 1:
        raise HTTPException(
            status_code=404,
            detail="Книгу не знайдено",
            headers={"X-Error": "book-missing"},
        )
    return {"id": book_id}


@app.post("/orders")
def create_order(order: Order) -> dict[str, str | int]:
    """Кидає доменний виняток — його ловить наш обробник вище."""
    if order.title == "Кобзар" and order.quantity > 2:
        raise OutOfStock(order.title)
    return {"title": order.title, "quantity": order.quantity}


@app.get("/boom")
def boom() -> None:
    """Незловлена помилка: без debug клієнт побачить лише 500."""
    raise ValueError("щось пішло не так усередині")
