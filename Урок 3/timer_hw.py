import time


def timer(func):
    def wrapper(n):
        start = time.time()
        result = func(n)
        print("Chas:", time.time() - start)
        return result

    return wrapper


@timer
def calc_sum(n):
    return sum(range(n))


print("Suma:", calc_sum(1000000))
