"""Абстрактный класс и интерфейс: чем отличаются в Python.

ABC — родитель с общим кодом, наследование обязательно.
Protocol — интерфейс по форме, наследование не нужно.
"""

from abc import ABC, abstractmethod
from typing import Protocol


class BaseNotifier(ABC):
    """Абстрактный класс: есть готовый код и есть дырка для наследника."""

    def __init__(self, sender: str) -> None:
        self.sender = sender

    def notify(self, text: str) -> str:
        """Общий сценарий отправки, одинаковый для всех наследников."""
        if not text:
            raise ValueError("Пустое сообщение отправлять нельзя")
        return f"[{self.sender}] {self.send(text)}"

    @abstractmethod
    def send(self, text: str) -> str:
        """Отправить сообщение конкретным способом."""


class EmailNotifier(BaseNotifier):
    """Отправка письмом."""

    def send(self, text: str) -> str:
        """Сформировать письмо."""
        return f"письмо: {text}"


class SmsNotifier(BaseNotifier):
    """Отправка сообщением."""

    def send(self, text: str) -> str:
        """Сформировать SMS."""
        return f"SMS: {text[:20]}"


class BrokenNotifier(BaseNotifier):
    """Наследник, который забыл реализовать send."""


class SupportsSend(Protocol):
    """Интерфейс: любой объект с методом send нужной формы."""

    def send(self, text: str) -> str:
        """Отправить сообщение."""
        ...


class Pigeon:
    """Почтовый голубь: про BaseNotifier ничего не знает."""

    def send(self, text: str) -> str:
        """Отнести записку."""
        return f"голубь несёт: {text}"


def broadcast(channels: list[SupportsSend], text: str) -> None:
    """Разослать текст по всем каналам, подходящим по форме."""
    for channel in channels:
        print(channel.send(text))


def show_abc() -> None:
    """Абстрактный класс даёт общий код и запрещает неполных наследников."""
    for notifier in (EmailNotifier("shop"), SmsNotifier("shop")):
        print(notifier.notify("Заказ готов"))

    try:
        BaseNotifier("shop")
    except TypeError as error:
        print("Ошибка:", error)

    try:
        BrokenNotifier("shop")
    except TypeError as error:
        print("Ошибка:", error)


def show_protocol() -> None:
    """Протокол не требует родства — достаточно подходящего метода."""
    broadcast([EmailNotifier("shop"), Pigeon()], "Привет")
    print("Голубь — наследник BaseNotifier?", isinstance(Pigeon(), BaseNotifier))


def main() -> None:
    """Показать оба подхода."""
    show_abc()
    show_protocol()


if __name__ == "__main__":
    main()
