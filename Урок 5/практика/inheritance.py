"""Наследование: общий родитель и наследники с разными правами.

Пример в тему урока: сервер решает, что разрешено пользователю.
"""


class User:
    """Обычный пользователь: может только читать."""

    role = "user"

    def __init__(self, name: str) -> None:
        self.name = name

    def can(self, action: str) -> bool:
        """Проверить, разрешено ли действие."""
        return action == "read"

    def describe(self) -> str:
        """Короткое описание пользователя."""
        return f"{self.name} ({self.role})"


class Guest(User):
    """Гость: тот же пользователь, но без имени и без прав."""

    role = "guest"

    def __init__(self) -> None:
        super().__init__("Аноним")

    def can(self, action: str) -> bool:
        """Гостю не разрешено ничего."""
        return False


class Admin(User):
    """Администратор: может всё, что обычный пользователь, и сверх того."""

    role = "admin"

    def __init__(self, name: str, department: str) -> None:
        super().__init__(name)
        self.department = department

    def can(self, action: str) -> bool:
        """Админу разрешено чтение, запись и удаление."""
        return super().can(action) or action in ("write", "delete")

    def describe(self) -> str:
        """Описание с отделом."""
        return f"{super().describe()}, отдел {self.department}"


def main() -> None:
    """Один цикл работает со всеми типами пользователей."""
    people: list[User] = [User("Ihor"), Guest(), Admin("Olena", "IT")]
    actions = ("read", "delete")

    for person in people:
        allowed = [action for action in actions if person.can(action)]
        print(f"{person.describe():<30} -> {allowed}")

    admin = people[2]
    print("Admin — это User?", isinstance(admin, User))
    print("MRO:", [cls.__name__ for cls in Admin.__mro__])


if __name__ == "__main__":
    main()
