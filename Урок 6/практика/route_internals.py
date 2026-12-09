"""Що насправді робить @app.route: декоратор — це звичайний виклик."""

import functools

from flask import Flask, jsonify
from flask.views import MethodView

app = Flask(__name__)


@app.route("/")
def index():
    """Головна сторінка з посиланнями на всі способи реєстрації."""
    links = "".join(
        f'<li><a href="{path}">{path}</a> — {note}</li>'
        for path, note in (
            ("/one", "звичайний декоратор"),
            ("/two", "route викликано вручну"),
            ("/three", "add_url_rule"),
            ("/four", "власний endpoint"),
            ("/five", "свій декоратор під route"),
            ("/six", "MethodView"),
            ("/map", "таблиця маршрутів"),
        )
    )
    return f"<h1>route зсередини</h1><ul>{links}</ul>"


@app.get("/map")
def route_map():
    """Показує таблицю маршрутів у браузері."""
    table = [
        {
            "rule": str(rule),
            "endpoint": rule.endpoint,
            "methods": sorted(rule.methods - {"HEAD", "OPTIONS"}),
        }
        for rule in sorted(app.url_map.iter_rules(), key=str)
    ]
    return jsonify(table)


@app.route("/one")
def one():
    """Звичайний спосіб: декоратор над функцією."""
    return jsonify(way="декоратор")


def two():
    """Та сама функція, але без декоратора."""
    return jsonify(way="ручний виклик route")


decorator = app.route("/two")
two = decorator(two)


def three():
    """Реєстрація без декоратора взагалі."""
    return jsonify(way="add_url_rule")


app.add_url_rule("/three", view_func=three)


def four():
    """Своє ім'я маршруту замість імені функції."""
    return jsonify(way="власний endpoint")


app.add_url_rule("/four", endpoint="custom_name", view_func=four)


def log_calls(func):
    """Декоратор, який рахує виклики обробника."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        wrapper.calls += 1
        return func(*args, **kwargs)

    wrapper.calls = 0
    return wrapper


@app.route("/five")
@log_calls
def five():
    """Спершу log_calls, потім реєстрація в таблиці маршрутів."""
    return jsonify(way="декоратор під route", calls=five.calls)


class BookAPI(MethodView):
    """Клас замість функцій: метод класу на кожен HTTP-метод."""

    def get(self):
        """Обробляє GET."""
        return jsonify(way="MethodView.get")

    def post(self):
        """Обробляє POST."""
        return jsonify(way="MethodView.post"), 201


app.add_url_rule("/six", view_func=BookAPI.as_view("book_api"))


def show_map() -> None:
    """Друкує таблицю маршрутів."""
    for rule in sorted(app.url_map.iter_rules(), key=str):
        if rule.endpoint == "static":
            continue
        methods = sorted(rule.methods - {"HEAD", "OPTIONS"})
        print(f"  {str(rule):10} endpoint={rule.endpoint:12} methods={methods}")


if __name__ == "__main__":
    print("route повертає:", type(app.route("/tmp")).__name__)
    print("таблиця маршрутів:")
    show_map()

    client = app.test_client()
    for path in ("/one", "/two", "/three", "/four", "/five", "/five", "/six"):
        print(f"  GET {path:8}", client.get(path).get_json())
    print("  POST /six  ", client.post("/six").get_json())

    print("\nсервер: http://127.0.0.1:5000/ (зупинити — Ctrl+C)")
    app.run(debug=True, port=5000, use_reloader=False)
