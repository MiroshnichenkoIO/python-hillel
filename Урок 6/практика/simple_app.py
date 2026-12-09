"""Найпростіший приклад Flask: три сторінки і лічильник."""

from flask import Flask

app = Flask(__name__)

visits = 0


@app.route("/")
def index() -> str:
    """Головна сторінка з посиланнями."""
    return """
        <h1>Привіт, Flask!</h1>
        <ul>
            <li><a href="/hello/Ігор">Привітатися</a></li>
            <li><a href="/sum/2/3">Порахувати 2 + 3</a></li>
            <li><a href="/counter">Лічильник</a></li>
        </ul>
    """


@app.route("/hello/<name>")
def hello(name: str) -> str:
    """Вітає користувача на ім'я з адреси."""
    return f"<h1>Привіт, {name}!</h1><a href='/'>Назад</a>"


@app.route("/sum/<int:a>/<int:b>")
def add(a: int, b: int) -> str:
    """Додає два числа з адреси."""
    return f"<h1>{a} + {b} = {a + b}</h1><a href='/'>Назад</a>"


@app.route("/counter")
def counter() -> str:
    """Рахує, скільки разів відкрили сторінку."""
    global visits
    visits += 1
    return f"<h1>Сторінку відкрито {visits} раз(ів)</h1><a href='/'>Назад</a>"


if __name__ == "__main__":
    app.run(debug=True, port=5000)
