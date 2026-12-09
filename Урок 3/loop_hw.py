def check_even(num: int) -> bool:
    """Виводить, чи парне число, і повертає результат перевірки."""
    if num % 2 == 0:
        print("Parne")
        return True
    else:
        print("Neparne")
        return False


def filter_even_numbers(numbers: list[int]) -> list[int]:
    """Повертає лише парні числа зі списку."""
    return [num for num in numbers if num % 2 == 0]


check_even(4)
check_even(7)
check_even(0)

print(filter_even_numbers([1, 2, 3, 4, 5, 6]))
print(filter_even_numbers([1, 3, 5]))
