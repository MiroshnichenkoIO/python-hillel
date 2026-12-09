"""Шаблонізатор зсередини: Environment, компіляція, власні фільтри."""

from jinja2 import Environment, FileSystemLoader, StrictUndefined, Template

BOOKS = [
    {"title": "Кобзар", "price": 250.0},
    {"title": "Лісова пісня", "price": 180.0},
]


def hryvnia(value: float) -> str:
    """Власний фільтр: форматує число як гривні."""
    return f"{value:.2f} грн"


def is_expensive(value: float) -> bool:
    """Власний тест: чи дорога книга."""
    return value > 200


def show_compiled() -> None:
    """Показує, що шаблон перетворюється на звичайний код Python."""
    env = Environment()
    source = "{% for book in books %}{{ book.title }};{% endfor %}"
    code = env.compile(source, raw=True)
    lines = [line for line in code.splitlines() if line.strip()]
    print("шаблон:", source)
    print("зкомпільований код (перші рядки):")
    for line in lines[:8]:
        print("   ", line)


def render_from_string() -> None:
    """Рендерить шаблон з рядка, без файлу."""
    template = Template("Привіт, {{ name }}! Книг: {{ books|length }}.")
    print(template.render(name="Ігор", books=BOOKS))


def custom_filters() -> None:
    """Реєструє власний фільтр, тест і глобальну функцію."""
    env = Environment()
    env.filters["hryvnia"] = hryvnia
    env.tests["expensive"] = is_expensive
    env.globals["shop"] = "Книгарня"

    template = env.from_string(
        "{{ shop }}: "
        "{% for book in books %}"
        "{{ book.title }} — {{ book.price|hryvnia }}"
        "{% if book.price is expensive %} (дорого){% endif %}; "
        "{% endfor %}"
    )
    print(template.render(books=BOOKS))


def strict_mode() -> None:
    """Порівнює поведінку при відсутній змінній."""
    soft = Environment().from_string("значення: [{{ missing }}]")
    print("за замовчуванням:", soft.render())

    strict = Environment(undefined=StrictUndefined).from_string("значення: {{ missing }}")
    try:
        strict.render()
    except Exception as error:
        print("StrictUndefined:", type(error).__name__, "-", error)


def from_files() -> None:
    """Завантажує шаблони з папки — так само робить Flask."""
    env = Environment(loader=FileSystemLoader("templates"))
    print("знайдені шаблони:", sorted(env.list_templates())[:5])


if __name__ == "__main__":
    print("1. Компіляція")
    show_compiled()
    print("\n2. Шаблон із рядка")
    render_from_string()
    print("\n3. Власні фільтр, тест і глобальна змінна")
    custom_filters()
    print("\n4. Відсутня змінна")
    strict_mode()
    print("\n5. Завантажувач файлів")
    from_files()
