def print_keys(d: dict) -> None:
    """Виводить усі ключі словника."""
    for k in d:
        print(k)


def merge_dicts(d1: dict, d2: dict) -> dict:
    """Об'єднує два словники в новий."""
    result = d1.copy()
    result.update(d2)
    return result


print_keys({"name": "Ihor", "age": 30, "city": "Kyiv"})

print(merge_dicts({"a": 1, "b": 2}, {"b": 3, "c": 4}))
print(merge_dicts({"a": 1, "b": 2}, {"b": 3, "c": 4, "d": 5}))
