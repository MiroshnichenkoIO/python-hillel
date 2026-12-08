"""Створює .env з .env.example: секрети випадкові, на екран не виводяться."""

import secrets
from pathlib import Path

HERE = Path(__file__).parent
SECRETS = {
    "DJANGO_SECRET_KEY",
    "JWT_SIGNING_KEY",
    "POSTGRES_PASSWORD",
    "DJANGO_SUPERUSER_PASSWORD",
}


def main():
    target = HERE / ".env"
    if target.exists():
        print(".env вже є — не чіпаю")
        return
    lines = []
    example = (HERE / ".env.example").read_text(encoding="utf-8")
    for line in example.splitlines():
        name, sep, value = line.partition("=")
        if sep and name in SECRETS and not value:
            line = f"{name}={secrets.token_urlsafe(48)}"
        lines.append(line)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(".env створено")


if __name__ == "__main__":
    main()
