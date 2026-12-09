def square(number: int | float) -> int | float:
    """Повертає квадрат числа."""
    return number ** 2


def add(first: int | float, second: int | float) -> int | float:
    """Повертає суму двох чисел."""
    return first + second


def divide(first: int, second: int) -> tuple[int, int]:
    """Повертає частку та залишок від ділення."""
    return first // second, first % second


print(square(5))
print(square(2.5))

print(add(3, 7))
print(add(1.5, 2.5))

print(divide(17, 5))
print(divide(10, 2))
