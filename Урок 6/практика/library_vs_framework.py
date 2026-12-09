"""Різниця між бібліотекою і фреймворком: хто кого викликає."""

import json
import statistics


def library_style() -> None:
    """Ми керуємо ходом програми і самі викликаємо бібліотеки."""
    prices = [899.0, 349.5, 1200.0]
    average = statistics.mean(prices)
    report = json.dumps({"average": average}, ensure_ascii=False)
    print("бібліотека:", report)


class MiniFramework:
    """Мінімальний фреймворк: тримає таблицю обробників і викликає їх сам."""

    def __init__(self) -> None:
        """Створює порожню таблицю маршрутів."""
        self.routes: dict[str, callable] = {}

    def route(self, path: str):
        """Реєструє функцію як обробник шляху."""

        def decorator(func):
            self.routes[path] = func
            return func

        return decorator

    def handle(self, path: str) -> str:
        """Знаходить обробник і викликає його замість нас."""
        handler = self.routes.get(path)
        if handler is None:
            return "404 Not Found"
        return handler()


app = MiniFramework()


@app.route("/")
def index() -> str:
    """Обробник головної сторінки."""
    return "головна"


@app.route("/about")
def about() -> str:
    """Обробник сторінки про нас."""
    return "про нас"


def framework_style() -> None:
    """Ми лише пишемо обробники, а ходом керує фреймворк."""
    for path in ("/", "/about", "/nope"):
        print("фреймворк:", path, "→", app.handle(path))


if __name__ == "__main__":
    library_style()
    framework_style()
    print("зареєстровані маршрути:", list(app.routes))
