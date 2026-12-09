"""Модуль json: как объекты Python превращаются в текст и обратно."""

import json
from datetime import date


class User:
    """Пользователь, которого нужно отдать по сети."""

    def __init__(self, name: str, birthday: date, active: bool = True) -> None:
        self.name = name
        self.birthday = birthday
        self.active = active

    def to_dict(self) -> dict:
        """Превратить объект в словарь, готовый к сериализации."""
        return {
            "name": self.name,
            "birthday": self.birthday.isoformat(),
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "User":
        """Собрать объект обратно из словаря."""
        return cls(
            name=data["name"],
            birthday=date.fromisoformat(data["birthday"]),
            active=data["active"],
        )

    def __repr__(self) -> str:
        return f"User({self.name!r}, {self.birthday}, active={self.active})"


def show_types() -> None:
    """Показать, во что превращаются питоновские типы."""
    data = {
        "строка": "Київ",
        "число": 42,
        "дробное": 3.14,
        "правда": True,
        "ничего": None,
        "список": [1, 2, 3],
        "словарь": {"вложенный": "да"},
    }
    print(json.dumps(data, ensure_ascii=False))
    print(json.dumps(data)[:60], "...")


def show_round_trip() -> None:
    """Туда и обратно: объект → текст → объект."""
    user = User("Ihor", date(1990, 5, 17))

    text = json.dumps(user.to_dict(), ensure_ascii=False, indent=2)
    print(text)

    restored = User.from_dict(json.loads(text))
    print("Восстановили:", restored)
    print("Тип даты снова date:", type(restored.birthday).__name__)


def show_traps() -> None:
    """Три места, где JSON ведёт себя не так, как словарь."""
    print(json.loads('{"1": "Ihor"}'))
    print(json.dumps({1: "Ihor"}))
    print(json.dumps({"кортеж": (1, 2)}))

    try:
        json.dumps({(2, 3): "кортеж как ключ"})
    except TypeError as error:
        print("Ошибка:", error)

    try:
        json.dumps({"дата": date.today()})
    except TypeError as error:
        print("Ошибка:", error)

    try:
        json.loads("{'name': 'Ihor'}")
    except json.JSONDecodeError as error:
        print("Ошибка разбора:", error.msg)


def main() -> None:
    """Показать типы, круговорот и ловушки."""
    show_types()
    print("---")
    show_round_trip()
    print("---")
    show_traps()


if __name__ == "__main__":
    main()
