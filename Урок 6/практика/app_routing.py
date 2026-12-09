"""Маршрутизація Flask: правила, конвертери, методи, url_for."""

from flask import Flask, jsonify, redirect, request, url_for

app = Flask(__name__)


@app.route("/")
def index():
    """Головна сторінка."""
    return jsonify(page="index")


@app.route("/books/")
def books():
    """Шлях зі слешем у кінці: без слеша буде перенаправлення."""
    return jsonify(page="books")


@app.route("/about")
def about():
    """Шлях без слеша: зі слешем буде 404."""
    return jsonify(page="about")


@app.route("/user/<username>")
def user(username: str):
    """Рядковий конвертер за замовчуванням."""
    return jsonify(converter="string", value=username, type=type(username).__name__)


@app.route("/post/<int:post_id>")
def post(post_id: int):
    """Цілочисловий конвертер."""
    return jsonify(converter="int", value=post_id, type=type(post_id).__name__)


@app.route("/price/<float:amount>")
def price(amount: float):
    """Дробовий конвертер."""
    return jsonify(converter="float", value=amount, type=type(amount).__name__)


@app.route("/files/<path:filename>")
def files(filename: str):
    """Конвертер path приймає й слеші всередині."""
    return jsonify(converter="path", value=filename)


@app.route("/archive/<int:year>/<int:month>")
def archive(year: int, month: int):
    """Кілька динамічних частин одразу."""
    return jsonify(year=year, month=month)


@app.route("/items", methods=["GET", "POST"])
def items():
    """Один шлях, два методи в одній функції."""
    return jsonify(method=request.method)


@app.get("/notes")
def notes_list():
    """Той самий шлях, метод GET."""
    return jsonify(action="list")


@app.post("/notes")
def notes_create():
    """Той самий шлях, метод POST — інша функція."""
    return jsonify(action="create"), 201


@app.route("/profile", defaults={"user_id": 0})
@app.route("/profile/<int:user_id>")
def profile(user_id: int):
    """Один обробник на два шляхи через defaults."""
    return jsonify(user_id=user_id)


@app.route("/old-page")
def old_page():
    """Перенаправлення на новий адрес."""
    return redirect(url_for("about"))


@app.get("/links")
def links():
    """Показує, як url_for будує адреси."""
    return jsonify(
        index=url_for("index"),
        post=url_for("post", post_id=42),
        archive=url_for("archive", year=2026, month=9),
        with_query=url_for("user", username="ігор", page=2),
        external=url_for("index", _external=True),
    )


@app.get("/routes")
def routes():
    """Віддає всю таблицю маршрутів застосунку."""
    table = []
    for rule in app.url_map.iter_rules():
        methods = sorted(rule.methods - {"HEAD", "OPTIONS"})
        table.append({"rule": str(rule), "endpoint": rule.endpoint, "methods": methods})
    return jsonify(sorted(table, key=lambda row: row["rule"]))


@app.errorhandler(404)
def not_found(error):
    """Своя відповідь на неіснуючий маршрут."""
    return jsonify(error="not found", path=request.path), 404


@app.errorhandler(405)
def not_allowed(error):
    """Своя відповідь на невірний метод."""
    return jsonify(error="method not allowed", method=request.method), 405


if __name__ == "__main__":
    app.run(debug=True, port=5000)
