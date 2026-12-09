class My:
    """Найпростіший об'єкт з ім'ям і привітанням."""

    def __init__(self, name: str) -> None:
        self.name = name

    def hello(self) -> str:
        """Повертає привітання."""
        return f"Привіт, {self.name}!"

    def __str__(self) -> str:
        return f"My({self.name})"


class Dog:
    """Пес із кличкою."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.tricks: list[str] = []

    def bark(self) -> str:
        """Повертає гавкіт із кличкою."""
        return f"{self.name}: Гав!"

    def learn(self, trick: str) -> None:
        """Додає трюк до списку цього пса."""
        self.tricks.append(trick)

    def __str__(self) -> str:
        return f"Dog({self.name}, тріків: {len(self.tricks)})"


my = My("Ігор")
print(my.hello())
print(my)

rex = Dog("Рекс")
bobik = Dog("Бобік")
rex.learn("сидіти")

print(rex)
print(bobik)
print(rex is bobik)
print(vars(rex))
