"""Найпростіший Flask-застосунок: один маршрут і запуск сервера."""

from flask import Flask

app = Flask(__name__)


@app.route("/")
def index() -> str:
    """Повертає привітання на головній сторінці."""
    return "Привіт, Flask!"


@app.route("/about")
def about() -> str:
    """Повертає короткий опис застосунку."""
    return "<h1>Про нас</h1><p>Це мій перший веб-застосунок.</p>"


if __name__ == "__main__":
    app.run(debug=True, port=5000)
