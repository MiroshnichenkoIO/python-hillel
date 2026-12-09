import time
from functools import wraps


def timer(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        spent = time.perf_counter() - start
        print(f"{func.__name__}: {spent:.6f} sek")
        return result

    return wrapper


@timer
def sum_builtin(n):
    return sum(range(n))


@timer
def sum_loop(n):
    total = 0
    for i in range(n):
        total += i
    return total


@timer
def sum_list(n):
    nums = [i for i in range(n)]
    return sum(nums)


@timer
def sum_formula(n):
    return (n - 1) * n // 2


N = 1_000_000

print("Suma chysel vid 0 do", N - 1)
print()

print("Rezultat:", sum_builtin(N))
print("Rezultat:", sum_loop(N))
print("Rezultat:", sum_list(N))
print("Rezultat:", sum_formula(N))
