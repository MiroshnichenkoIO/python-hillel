nums = [1, 2, 3, 4, 5]
nums.append(6)
nums = [1, 2, 2, 3, 2, 5]
print(nums.count(2))  # 3
nums.index(1)
a = [1, 2, 3]
b = a

b.append(4)
print(a)  # [1, 2, 3, 4]  ← изменился и a!

print(id(a) == id(b))  # True — это ОДИН список с двумя именами




def f():
    global x
    x = 20

x = 10
f()
print(x)  # 20 — глобальная изменена

def logger(func):
    def wrapper(a, b):
        print("Вызываю", func.__name__)
        result = func(a, b)
        print("Результат:", result)
        return result
    return wrapper


def add(a, b):
    return a + b


add = logger(add)   # ← вот вся суть
print(add(2, 3))

def logger(func):
    def wrapper(a, b):
        print("Вызываю", func.__name__)
        result = func(a, b)
        print("Результат:", result)
        return result
    return wrapper


def add(a, b):
    return a + b


add = logger(add)   # ← вот вся суть
print(add(2, 3))
