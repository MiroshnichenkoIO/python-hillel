"""Функції вищого порядку: приймають функцію або повертають функцію."""

import functools
import time
from typing import Callable

BOOKS = [
    {"title": "Кобзар", "author": "Шевченко", "price": 250.0},
    {"title": "Лісова пісня", "author": "Українка", "price": 180.0},
    {"title": "Тіні забутих предків", "author": "Коцюбинський", "price": 195.5},
]


def apply_discount(price: float) -> float:
    """Знижує ціну на десять відсотків."""
    return round(price * 0.9, 2)


def transform_prices(books: list[dict], rule: Callable[[float], float]) -> list[float]:
    """Приймає функцію і застосовує її до кожної ціни."""
    return [rule(book["price"]) for book in books]


def make_multiplier(factor: float) -> Callable[[float], float]:
    """Повертає нову функцію, яка пам'ятає свій множник."""

    def multiply(value: float) -> float:
        return round(value * factor, 2)

    return multiply


def timer(func: Callable) -> Callable:
    """Декоратор: вимірює час роботи функції."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        spent = time.perf_counter() - start
        print(f"  {func.__name__} виконалась за {spent:.4f} с")
        return result

    return wrapper


@timer
def total_price(books: list[dict]) -> float:
    """Рахує загальну вартість книг."""
    return sum(book["price"] for book in books)


def main() -> None:
    """Показує всі різновиди функцій вищого порядку."""
    print("1. Функція як значення")
    rule = apply_discount
    print("  ", rule(250.0), "| ім'я функції:", rule.__name__)

    print("2. Функція як аргумент")
    print("  ", transform_prices(BOOKS, apply_discount))
    print("  ", transform_prices(BOOKS, lambda price: price + 50))

    print("3. Функція повертає функцію (замикання)")
    to_uah = make_multiplier(41.5)
    half = make_multiplier(0.5)
    print("   10 доларів =", to_uah(10), "| половина 250 =", half(250))

    print("4. Вбудовані функції вищого порядку")
    prices = [book["price"] for book in BOOKS]
    print("   map:   ", list(map(apply_discount, prices)))
    print("   filter:", list(filter(lambda p: p > 190, prices)))
    print("   sorted:", [b["title"] for b in sorted(BOOKS, key=lambda b: b["price"])])
    print("   max:   ", max(BOOKS, key=lambda b: b["price"])["title"])
    print("   reduce:", functools.reduce(lambda a, b: a + b, prices))

    print("5. Декоратор")
    print("   разом:", total_price(BOOKS))
    print("   ім'я збережено:", total_price.__name__)

    print("6. partial — закріпити аргумент")
    round2 = functools.partial(round, ndigits=2)
    print("  ", round2(195.5555))


if __name__ == "__main__":
    main()
