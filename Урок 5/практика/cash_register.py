"""Касса: наследование классов и наследование интерфейсов.

Payment — базовый интерфейс оплаты.
Refundable — интерфейс, унаследованный от Payment и расширенный возвратом.
"""

from abc import ABC, abstractmethod


class Payment(ABC):
    """Интерфейс оплаты: любой способ умеет платить."""

    name = "оплата"

    @abstractmethod
    def pay(self, amount: float) -> str:
        """Провести оплату на сумму."""


class Refundable(Payment, ABC):
    """Интерфейс, унаследованный от Payment: платит и умеет вернуть."""

    @abstractmethod
    def refund(self, amount: float) -> str:
        """Вернуть сумму покупателю."""


class Cash(Payment):
    """Оплата наличными: возврат через кассу не оформляется."""

    name = "наличные"

    def pay(self, amount: float) -> str:
        """Принять наличные."""
        return f"принято наличными {amount:.2f}"


class Card(Refundable):
    """Оплата картой: поддерживает возврат."""

    name = "карта"

    def __init__(self, number: str) -> None:
        self.__number = number

    @property
    def masked_number(self) -> str:
        """Номер карты, скрытый до последних четырёх цифр."""
        return f"**** {self.__number[-4:]}"

    def pay(self, amount: float) -> str:
        """Списать сумму с карты."""
        return f"списано {amount:.2f} с карты {self.masked_number}"

    def refund(self, amount: float) -> str:
        """Вернуть сумму на карту."""
        return f"возврат {amount:.2f} на карту {self.masked_number}"


class CashRegister:
    """Касса: считает покупки и работает с любым способом оплаты."""

    def __init__(self) -> None:
        self._items: list[tuple[str, float]] = []

    def add(self, title: str, price: float) -> None:
        """Добавить товар в чек."""
        if price <= 0:
            raise ValueError("Цена должна быть больше нуля")
        self._items.append((title, price))

    @property
    def total(self) -> float:
        """Итоговая сумма чека."""
        return sum(price for _, price in self._items)

    def checkout(self, method: Payment) -> str:
        """Закрыть чек выбранным способом оплаты."""
        if not self._items:
            raise ValueError("Чек пустой")
        result = method.pay(self.total)
        self._items.clear()
        return f"[{method.name}] {result}"

    def refund(self, method: Payment, amount: float) -> str:
        """Оформить возврат, если способ оплаты это позволяет."""
        if not isinstance(method, Refundable):
            return f"[{method.name}] возврат не поддерживается"
        return f"[{method.name}] {method.refund(amount)}"


def main() -> None:
    """Пробить два чека разными способами оплаты."""
    register = CashRegister()
    register.add("Хлеб", 32.50)
    register.add("Молоко", 41.00)
    print("Итого:", f"{register.total:.2f}")

    cash = Cash()
    card = Card("4441111122223333")

    print(register.checkout(cash))

    register.add("Кофе", 210.00)
    print(register.checkout(card))

    print(register.refund(card, 210.00))
    print(register.refund(cash, 32.50))

    print("Card — это Payment?", isinstance(card, Payment))
    print("MRO:", [cls.__name__ for cls in Card.__mro__])


if __name__ == "__main__":
    main()
