from typing import Callable

# Перевіряє, чи парне число, і повертає текст
check_even: Callable[[int], str] = lambda num: "Parne" if num % 2 == 0 else "Neparne"


print(check_even(4))
print(check_even(7))
print(check_even(0))
print(check_even(-1))
