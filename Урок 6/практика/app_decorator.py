"""Власний декоратор у Flask: перевірка токена перед обробником."""

import functools

from flask import Flask, jsonify, request

app = Flask(__name__)

TOKEN = "secret123"


def require_token(func):
    """Пропускає далі лише запити з правильним токеном."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if request.headers.get("X-Token") != TOKEN:
            return jsonify(error="unauthorized"), 401
        return func(*args, **kwargs)

    return wrapper


@app.get("/public")
def public():
    """Відкритий маршрут."""
    return jsonify(message="це бачать усі")


@app.get("/private")
@require_token
def private():
    """Захищений маршрут: спершу спрацює декоратор."""
    return jsonify(message="це бачать лише свої")


if __name__ == "__main__":
    app.run(debug=True, port=5000)
