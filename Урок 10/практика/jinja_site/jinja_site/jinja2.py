"""Оточення Jinja2 для Django.

Django сам не кладе в Jinja2 ані `url`, ані `static` — у DTL це теги
`{% url %}` / `{% static %}`, у Jinja2 тегів немає, тому даємо функції.
"""
from django.templatetags.static import static
from django.urls import reverse
from jinja2 import Environment


def environment(**options) -> Environment:
    env = Environment(**options)
    env.globals.update(
        static=static,
        url=reverse,
    )
    return env
