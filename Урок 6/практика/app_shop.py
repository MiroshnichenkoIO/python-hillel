"""Шаблонізатор на справжньому HTML-файлі: каталог із пошуком."""

from datetime import datetime

from flask import Flask, render_template, request

app = Flask(__name__)

BOOKS = [
    {
        "title": "Кобзар",
        "author": "Шевченко",
        "year": 1840,
        "price": 250.0,
        "description": "Збірка поезій, з якої починається нова українська література.",
    },
    {
        "title": "Лісова пісня",
        "author": "Українка",
        "year": 1911,
        "price": 180.0,
        "description": "Драма-феєрія про Мавку, лісових істот і людський світ.",
    },
    {
        "title": "Тіні забутих предків",
        "author": "Коцюбинський",
        "year": 1911,
        "price": 195.5,
        "description": "Повість про гуцульське життя, кохання Івана та Марічки.",
    },
    {
        "title": "Місто",
        "author": "Підмогильний",
        "year": 1928,
        "price": 210.0,
        "description": "Роман про молоду людину, яка підкорює Київ двадцятих років.",
    },
]


@app.template_filter("hryvnia")
def hryvnia(value: float) -> str:
    """Форматує число як гривні."""
    return f"{value:.2f} грн"


@app.template_filter("short")
def short(value: str, size: int = 40) -> str:
    """Обрізає довгий текст."""
    return value if len(value) <= size else value[: size - 1] + "…"


@app.template_test("expensive")
def is_expensive(value: float) -> bool:
    """Перевіряє, чи ціна вища за двісті."""
    return value > 200


@app.context_processor
def inject_now() -> dict[str, str]:
    """Додає час у кожен шаблон."""
    return {"now": datetime.now().strftime("%d.%m.%Y %H:%M")}


def search(query: str) -> list[dict]:
    """Шукає книги за назвою або автором."""
    if not query:
        return BOOKS
    needle = query.lower()
    return [
        book
        for book in BOOKS
        if needle in book["title"].lower() or needle in book["author"].lower()
    ]


@app.get("/")
def shop() -> str:
    """Показує каталог, за потреби відфільтрований пошуком."""
    query = request.args.get("q", "").strip()
    return render_template("shop.html", books=search(query), query=query)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
