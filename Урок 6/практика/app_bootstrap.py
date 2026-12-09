"""Та сама анкета, але оформлена Bootstrap: порівняння двох підходів."""

from flask import Flask, render_template, request

app = Flask(__name__)

answers: list[dict[str, str | bool]] = []


def read_form() -> dict[str, str | bool]:
    """Збирає відповідь із даних форми."""
    return {
        "name": request.form.get("name", "").strip(),
        "age": request.form.get("age", ""),
        "genre": request.form.get("genre", ""),
        "subscribe": request.form.get("subscribe") == "yes",
    }


@app.get("/")
def index() -> str:
    """Показує сторінку, оформлену Bootstrap."""
    return render_template("bootstrap_demo.html", answers=answers)


@app.post("/form")
def submit() -> str:
    """Приймає анкету і повертає сторінку з повідомленням."""
    answer = read_form()
    answers.append(answer)
    return render_template(
        "bootstrap_demo.html",
        answers=answers,
        message=f"Дякуємо, {answer['name']}! Відповідь збережено.",
    )


@app.get("/plain")
def plain() -> str:
    """Показує стару версію на власному CSS для порівняння."""
    return render_template("demo.html", answers=answers)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
