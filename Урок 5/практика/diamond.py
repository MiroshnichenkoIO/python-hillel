r"""Проблема ромба: один прародитель достаётся двумя путями.

    Terminal
    /      \
Fiscal   Online
    \      /
   SmartCash
"""


class Terminal:
    """Общий прародитель: умеет печатать строку чека."""

    def receipt(self, amount: float) -> str:
        """Базовая строка чека."""
        return f"ЧЕК: {amount:.2f}"


class Fiscal(Terminal):
    """Фискальный модуль: добавляет к чеку налог."""

    def receipt(self, amount: float) -> str:
        """Дописать строку про налог."""
        return f"{super().receipt(amount)} | налог {amount * 0.2:.2f}"


class Online(Terminal):
    """Онлайн-модуль: добавляет к чеку отметку об отправке."""

    def receipt(self, amount: float) -> str:
        """Дописать строку про отправку в налоговую."""
        return f"{super().receipt(amount)} | отправлено online"


class SmartCash(Fiscal, Online):
    """Умная касса: наследует оба модуля сразу."""


def main() -> None:
    """Показать, в каком порядке Python обходит ромб."""
    register = SmartCash()
    print(register.receipt(100))
    print("MRO:", [cls.__name__ for cls in SmartCash.__mro__])
    print("Terminal вызван один раз:", SmartCash.__mro__.count(Terminal))


if __name__ == "__main__":
    main()
