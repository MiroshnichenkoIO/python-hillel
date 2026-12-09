# Створити абстрактний клас Animal (name, age, абстрактний say()), три
# нащадки — Cow, Horse, Cat, зробити 10 екземплярів 

from abc import ABC, abstractmethod


class Animal(ABC):
    """Будь-яка тварина"""

    def __init__(self, name: str, age: int) -> None:
        self.name = name
        self.age = age

    @abstractmethod
    def say(self) -> str:
        """Голос тварини."""

    def info(self) -> str:
        """Повертає рядок з кличкою, віком і голосом."""
        return f"{self.name}, {self.age} р. — {self.say()}"

    def __str__(self) -> str:
        return f"{type(self).__name__}({self.name}, {self.age})"


class Cow(Animal):
    """Корова."""

    def say(self) -> str:
        return "Му!"


class Horse(Animal):
    """Кінь."""

    def say(self) -> str:
        return "Іго-го!"


class Cat(Animal):
    """Кіт."""

    def say(self) -> str:
        return "Мяу!"


farm: list[Animal] = [
    Cow("Зірка", 5),
    Cow("Ромашка", 3),
    Cow("Марта", 7),
    Horse("Буцефал", 6),
    Horse("Вітер", 4),
    Horse("Гнідко", 9),
    Cat("Мурчик", 2),
    Cat("Барсик", 1),
    Cat("Сніжок", 4),
    Cat("Пушок", 3),
]

for animal in farm:
    print(animal.info())

print()
print(f"Усього тварин: {len(farm)}")
print(f"Котів: {sum(1 for a in farm if isinstance(a, Cat))}")
print(f"Середній вік: {sum(a.age for a in farm) / len(farm):.1f}")

print()
print(farm[0])
print(vars(farm[0]))
