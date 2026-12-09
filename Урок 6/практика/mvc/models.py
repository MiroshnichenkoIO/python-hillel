"""Model: дані та правила роботи з ними. Про HTTP нічого не знає."""

from dataclasses import dataclass, asdict


@dataclass
class Book:
    """Книга з назвою, автором і ціною."""

    id: int
    title: str
    author: str
    price: float

    def to_dict(self) -> dict[str, str | int | float]:
        """Повертає книгу у вигляді словника."""
        return asdict(self)


class BookRepository:
    """Сховище книг: уся робота з даними зібрана тут."""

    def __init__(self) -> None:
        """Створює сховище з двома книгами."""
        self._books: dict[int, Book] = {
            1: Book(1, "Кобзар", "Шевченко", 250.0),
            2: Book(2, "Лісова пісня", "Українка", 180.0),
        }
        self._next_id = 3

    def all(self) -> list[Book]:
        """Повертає всі книги."""
        return list(self._books.values())

    def get(self, book_id: int) -> Book | None:
        """Повертає книгу або None."""
        return self._books.get(book_id)

    def add(self, title: str, author: str, price: float) -> Book:
        """Додає книгу і повертає створений об'єкт."""
        book = Book(self._next_id, title, author, price)
        self._books[book.id] = book
        self._next_id += 1
        return book

    def total_price(self) -> float:
        """Повертає сумарну вартість усіх книг."""
        return sum(book.price for book in self._books.values())


repository = BookRepository()
