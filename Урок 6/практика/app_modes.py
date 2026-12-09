"""Два режими роботи: налагодження і звичайний."""

import os

from flask import Flask, jsonify


class BaseConfig:
    """Спільні налаштування."""

    DEBUG = False
    TESTING = False
    SECRET_KEY = "change-me"
    JSON_SORT_KEYS = False


class DevConfig(BaseConfig):
    """Режим розробки: докладні помилки й автоперезапуск."""

    DEBUG = True
    SECRET_KEY = "dev-key"


class ProdConfig(BaseConfig):
    """Бойовий режим: жодних подробиць назовні."""

    DEBUG = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "set-me-in-env")


def create_app(config: type[BaseConfig] = DevConfig) -> Flask:
    """Створює застосунок із вказаною конфігурацією."""
    app = Flask(__name__)
    app.config.from_object(config)

    @app.get("/")
    def info():
        """Показує, в якому режимі працює застосунок."""
        return jsonify(
            debug=app.debug,
            testing=app.testing,
            config=config.__name__,
        )

    @app.get("/boom")
    def boom():
        """Навмисна помилка, щоб побачити різницю режимів."""
        return str(1 / 0)

    return app


app = create_app(ProdConfig if os.environ.get("MODE") == "prod" else DevConfig)

if __name__ == "__main__":
    app.run(port=5000)
