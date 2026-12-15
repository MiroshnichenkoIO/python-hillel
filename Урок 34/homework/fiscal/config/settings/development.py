"""Розробка."""

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, INSTALLED_APPS, LOGGING, MIDDLEWARE, env

DEBUG = env.bool("DEBUG", default=True)

INSTALLED_APPS = [*INSTALLED_APPS, "debug_toolbar"]

MIDDLEWARE = [
    MIDDLEWARE[0],
    "debug_toolbar.middleware.DebugToolbarMiddleware",
    *MIDDLEWARE[1:],
]

INTERNAL_IPS = ["127.0.0.1"]

LOGGING["handlers"]["file"] = {
    "class": "logging.FileHandler",
    "filename": BASE_DIR / "fiscal.log",
    "encoding": "utf-8",
    "formatter": "simple",
}
for logger in LOGGING["loggers"].values():
    logger["handlers"] = ["console", "file"]
