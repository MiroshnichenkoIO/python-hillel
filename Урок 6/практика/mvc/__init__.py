"""Пакет застосунку: фабрика create_app збирає частини разом."""

from flask import Flask

from .controllers import books_bp


def create_app() -> Flask:
    """Створює застосунок і реєструє маршрути."""
    app = Flask(__name__)
    app.register_blueprint(books_bp)
    return app
