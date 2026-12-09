"""Власні фільтри та глобальні змінні шаблонів у Flask."""

from datetime import datetime

from flask import Flask, render_template_string

app = Flask(__name__)


@app.template_filter("hryvnia")
def hryvnia(value: float) -> str:
    """Форматує число як гривні."""
    return f"{value:.2f} грн"


@app.template_filter("short")
def short(value: str, size: int = 20) -> str:
    """Обрізає рядок до вказаної довжини."""
    return value if len(value) <= size else value[: size - 1] + "…"


@app.template_test("expensive")
def is_expensive(value: float) -> bool:
    """Перевіряє, чи ціна вища за двісті."""
    return value > 200


@app.template_global("now")
def now() -> str:
    """Повертає поточний час для будь-якого шаблону."""
    return datetime.now().strftime("%H:%M:%S")


TEMPLATE = """
{%- for book in books %}
{{ book.title|short(12) }} — {{ book.price|hryvnia }}
{{- " (дорого)" if book.price is expensive else "" }}
{% endfor -%}
Сформовано о {{ now() }}
"""


@app.get("/")
def index() -> str:
    """Рендерить шаблон із рядка, щоб усе було в одному файлі."""
    books = [
        {"title": "Кобзар", "price": 250.0},
        {"title": "Тіні забутих предків", "price": 195.5},
    ]
    return "<pre>" + render_template_string(TEMPLATE, books=books) + "</pre>"


if __name__ == "__main__":
    app.run(debug=True, port=5000)
