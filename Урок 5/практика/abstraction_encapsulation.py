"""Абстракция и инкапсуляция на двух примерах.

Абстракция — что видно снаружи (упрощённая картина).
Инкапсуляция — как закрыто остальное (подчёркивания и свойства).
"""

from abc import ABC, abstractmethod


class Storage(ABC):
    """Абстракция хранилища: снаружи есть только save и load."""

    @abstractmethod
    def save(self, key: str, value: str) -> None:
        """Сохранить значение по ключу."""

    @abstractmethod
    def load(self, key: str) -> str | None:
        """Прочитать значение по ключу."""


class MemoryStorage(Storage):
    """Хранилище в оперативной памяти."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def save(self, key: str, value: str) -> None:
        """Сохранить значение в словарь."""
        self._data[key] = value

    def load(self, key: str) -> str | None:
        """Прочитать значение из словаря."""
        return self._data.get(key)


class FileStorage(Storage):
    """Хранилище в текстовом файле."""

    def __init__(self, path: str) -> None:
        self._path = path

    def save(self, key: str, value: str) -> None:
        """Дописать пару 'ключ=значение' в конец файла."""
        with open(self._path, "a", encoding="utf-8") as file:
            file.write(f"{key}={value}\n")

    def load(self, key: str) -> str | None:
        """Найти последнее значение ключа в файле."""
        found: str | None = None
        for line in self._read_lines():
            name, _, value = line.partition("=")
            if name == key:
                found = value
        return found

    def _read_lines(self) -> list[str]:
        """Прочитать строки файла, если он существует."""
        try:
            with open(self._path, encoding="utf-8") as file:
                return [line.rstrip("\n") for line in file]
        except FileNotFoundError:
            return []


class CoffeeMachine:
    """Один класс, где видно оба принципа сразу.

    Абстракция: снаружи есть только make_coffee().
    Инкапсуляция: вода и шаги приготовления закрыты.
    """

    def __init__(self, water: int = 500) -> None:
        self.__water = water

    @property
    def water(self) -> int:
        """Остаток воды в миллилитрах."""
        return self.__water

    def make_coffee(self) -> str:
        """Сварить чашку кофе."""
        if self.__water < 150:
            raise ValueError("Мало воды, залей бак")
        self.__heat_water()
        self.__grind_beans()
        self.__water -= 150
        return "Кофе готов"

    def refill(self, amount: int) -> None:
        """Долить воду в бак."""
        if amount <= 0:
            raise ValueError("Долить можно только положительный объём")
        self.__water += amount

    def __heat_water(self) -> None:
        """Нагреть воду до рабочей температуры."""

    def __grind_beans(self) -> None:
        """Смолоть зёрна."""


class BankAccount:
    """Счёт: баланс закрыт, менять его можно только правильными способами."""

    def __init__(self, owner: str, balance: float = 0) -> None:
        self.owner = owner
        self.__balance = balance

    @property
    def balance(self) -> float:
        """Текущий баланс, только на чтение."""
        return self.__balance

    def deposit(self, amount: float) -> None:
        """Пополнить счёт на положительную сумму."""
        if amount <= 0:
            raise ValueError("Сумма пополнения должна быть больше нуля")
        self.__balance += amount

    def withdraw(self, amount: float) -> None:
        """Снять сумму, если её хватает на счёте."""
        if amount > self.__balance:
            raise ValueError("Недостаточно средств")
        self.__balance -= amount


def show_abstraction() -> None:
    """Один код работает с разными хранилищами через общий интерфейс."""
    storages: list[Storage] = [MemoryStorage(), FileStorage("storage.txt")]
    for storage in storages:
        storage.save("city", "Kyiv")
        print(type(storage).__name__, "->", storage.load("city"))


def show_one_class() -> None:
    """Оба принципа в одном классе: кнопка снаружи, шаги внутри."""
    machine = CoffeeMachine(300)
    print(machine.make_coffee(), "| вода:", machine.water)
    print(machine.make_coffee(), "| вода:", machine.water)

    try:
        machine.make_coffee()
    except ValueError as error:
        print("Ошибка:", error)

    print("Методы снаружи:", [name for name in dir(machine) if not name.startswith("_")])


def show_encapsulation() -> None:
    """Баланс меняется только через методы счёта."""
    account = BankAccount("Ihor", 100)
    account.deposit(50)
    account.withdraw(30)
    print("Баланс:", account.balance)

    try:
        account.deposit(-1000)
    except ValueError as error:
        print("Ошибка:", error)

    try:
        print(account.__balance)
    except AttributeError as error:
        print("Ошибка:", error)

    try:
        account.balance = 1_000_000
    except AttributeError as error:
        print("Ошибка:", error)


def main() -> None:
    """Показать оба примера."""
    show_abstraction()
    show_one_class()
    show_encapsulation()


if __name__ == "__main__":
    main()
