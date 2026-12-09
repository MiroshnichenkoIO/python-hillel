"""Сторінка з HTML-формою: показує зв'язку шаблон — форма — обробник."""

from flask import Flask, render_template, request

app = Flask(__name__)

answers: list[dict[str, str | bool]] = []


@app.get("/")
def index() -> str:
    """Показує сторінку з формою та таблицею відповідей."""
    return render_template("demo.html", answers=answers)


@app.post("/form")
def submit() -> str:
    """Приймає дані форми і додає їх у таблицю."""
    answer = {
        "name": request.form.get("name", "").strip(),
        "age": request.form.get("age", ""),
        "genre": request.form.get("genre", ""),
        "subscribe": request.form.get("subscribe") == "yes",
    }
    answers.append(answer)
    return render_template(
        "demo.html",
        answers=answers,
        message=f"Дякуємо, {answer['name']}!",
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
