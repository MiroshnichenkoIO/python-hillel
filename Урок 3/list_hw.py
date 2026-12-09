def average(numbers: list[int | float]) -> float:
    """Повертає середнє арифметичне списку чисел."""
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)


def common_elements(list1: list, list2: list) -> list:
    """Повертає спільні елементи двох списків без повторів."""
    return list(set(list1) & set(list2))


print(average([1, 2, 3, 4, 5]))
print(average([10, 20]))

print(common_elements([1, 2, 3, 4], [3, 4, 5, 6]))
print(common_elements(['a', 'b'], ['b', 'c']))
