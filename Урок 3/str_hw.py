def str_length(text: str) -> int:
    """Повертає довжину рядка."""
    return len(text)


def join_str(first: str, second: str) -> str:
    """Об'єднує два рядки в один."""
    return first + second


print(str_length("Python"))
print(str_length("Privit, Ihor!"))
print(str_length(""))

print(join_str("Privit, ", "Ihor!"))
print(join_str("Py", "thon"))
