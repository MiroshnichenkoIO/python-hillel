"""Функция type: узнать класс объекта и создать класс на лету.

type(obj) — какой это класс.
type(name, bases, namespace) — создать новый класс без слова class.
"""


class Terminal:
    """Базовый терминал кассы."""

    def receipt(self, amount: float) -> str:
        """Базовая строка чека."""
        return f"ЧЕК: {amount:.2f}"


class Fiscal(Terminal):
    """Фискальный модуль."""

    def receipt(self, amount: float) -> str:
        """Дописать строку про налог."""
        return f"{super().receipt(amount)} | налог {amount * 0.2:.2f}"


def show_type_of_object() -> None:
    """type сообщает точный класс, isinstance учитывает родителей."""
    fiscal = Fiscal()

    print("type:", type(fiscal))
    print("имя класса:", type(fiscal).__name__)
    print("type(fiscal) is Fiscal:", type(fiscal) is Fiscal)
    print("type(fiscal) is Terminal:", type(fiscal) is Terminal)
    print("isinstance(fiscal, Terminal):", isinstance(fiscal, Terminal))
    print("класс Fiscal сам сделан из:", type(Fiscal))


def show_class_creation() -> None:
    """Слово class — это сахар над вызовом type с тремя аргументами."""
    def receipt(self: object, amount: float) -> str:
        """Чек онлайн-модуля."""
        return f"ЧЕК: {amount:.2f} | отправлено online"

    Online = type("Online", (Terminal,), {"receipt": receipt, "name": "online"})

    online = Online()
    print(online.receipt(100))
    print("Online — наследник Terminal?", issubclass(Online, Terminal))
    print("MRO:", [cls.__name__ for cls in Online.__mro__])


def show_dynamic_diamond() -> None:
    """Ромб, собранный на лету: правила MRO те же самые."""
    Online = type("Online", (Terminal,), {})
    SmartCash = type("SmartCash", (Fiscal, Online), {})

    print(SmartCash().receipt(100))
    print("MRO:", [cls.__name__ for cls in SmartCash.__mro__])

    try:
        type("Broken", (Terminal, Fiscal), {})
    except TypeError as error:
        print("Ошибка:", error)


def main() -> None:
    """Показать оба применения type."""
    show_type_of_object()
    show_class_creation()
    show_dynamic_diamond()


if __name__ == "__main__":
    main()
