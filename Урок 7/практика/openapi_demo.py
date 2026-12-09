"""Звідки береться /docs: FastAPI сам будує схему OpenAPI з наших анотацій.

Запуск:
    python openapi_demo.py
"""

import json

from app_books import app


def main() -> None:
    """Друкує маршрути, схеми та шматок згенерованого JSON."""
    schema = app.openapi()

    print("Версія OpenAPI:", schema["openapi"])
    print("Назва сервісу:", schema["info"]["title"])

    print("\nМаршрути:")
    for path, methods in schema["paths"].items():
        verbs = ", ".join(method.upper() for method in methods)
        print(f"  {path:<24} {verbs}")

    print("\nСхеми, зібрані з моделей Pydantic:")
    for name in schema["components"]["schemas"]:
        print(f"  {name}")

    fragment = schema["components"]["schemas"]["BookIn"]
    print("\nОпис BookIn у схемі:")
    print(json.dumps(fragment, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
