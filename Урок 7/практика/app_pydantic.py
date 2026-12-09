"""Pydantic: схема замість ланцюжка if, і окремі моделі на вхід та вихід.

Запуск:
    uvicorn app_pydantic:app --reload
"""

from datetime import date
from typing import Annotated

from fastapi import Body, FastAPI
from pydantic import BaseModel, EmailStr, Field, field_validator

app = FastAPI(title="Pydantic-моделі")


class Author(BaseModel):
    """Вкладена модель — усередині книги буде окремий об'єкт."""

    name: str = Field(min_length=2, max_length=80)
    country: str = "Україна"


class BookIn(BaseModel):
    """Те, що надсилає клієнт."""

    title: str = Field(min_length=1, max_length=200)
    year: int = Field(ge=1450, le=2100)
    price: float = Field(gt=0, description="Ціна у гривнях")
    author: Author
    tags: list[str] = []

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        """Свій валідатор: пробіли — це не назва."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Назва не може складатись із пробілів")
        return cleaned


class BookOut(BookIn):
    """Те, що віддає сервер: те саме плюс службові поля."""

    id: int
    created: date


class UserIn(BaseModel):
    """Приклад із паролем: показує, навіщо різні моделі на вхід і вихід."""

    email: EmailStr
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    """Пароль сюди не входить — і не потрапить у відповідь фізично."""

    email: EmailStr


@app.post("/books", response_model=BookOut, status_code=201)
def create_book(book: BookIn) -> BookOut:
    """У функцію приходить уже перевірений об'єкт, а не сирий словник."""
    return BookOut(id=1, created=date.today(), **book.model_dump())


@app.post("/users", response_model=UserOut)
def create_user(user: UserIn) -> UserIn:
    """Повертаємо модель із паролем, але response_model зрізає зайве."""
    return user


@app.post("/price")
def calculate(
    amount: Annotated[float, Body(gt=0)],
    discount: Annotated[float, Body(ge=0, le=0.9)] = 0.0,
) -> dict[str, float]:
    """Кілька простих значень у тілі — через Body, без окремої моделі."""
    return {"total": round(amount * (1 - discount), 2)}
