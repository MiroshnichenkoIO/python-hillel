"""Збірка PDF усіх уроків 3-27: конспект, простими словами, практика."""

import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("md2pdf", r"D:\PY\Урок 1\md2pdf.py")
md2pdf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md2pdf)

TOPICS = {
    3: "Списки, словники, функції",
    4: "ООП, класи, SOLID",
    5: "Клієнт-серверна модель через ООП",
    6: "Flask, перші кроки у веб-фреймворках",
    7: "FastAPI",
    8: "Введення в SQL, запити та нормалізація",
    9: "CRUD із SQLAlchemy 2 + PostgreSQL",
    10: "Django, вступ та налаштування проєкту з SQLite",
    11: "Моделі та Django ORM з SQLite",
    12: "Адміністративна панель та форми в Django",
    13: "Views у Django, FBV та CBV",
    14: "Views у Django, Mixins та обробка помилок",
    15: "Темплейтінг та контекст у Django",
    16: "Авторизація та безпека в Django",
    17: "Дебагінг, оптимізація та middleware",
    18: "Docker, контейнеризація Python-додатків",
    19: "Docker Compose, оркестрація та міграція на PostgreSQL",
    20: "Бізнес-логіка, моделі e-commerce та кошик товарів",
    21: "Інтеграція платежів та транзакційність",
    22: "Емейли, файлові операції та інтернаціоналізація",
    23: "Асинхронність у Django",
    24: "Тестування в Django, unit та integration тести",
    25: "Practical AI for Python Developers",
    26: "DRF, базовий CRUD з ViewSet та generics",
    27: "DRF, пагінація, APIView та кастомні ендпоінти",
    28: "DRF, автентифікація, права та JWT",
    29: "Кешування з Redis",
    30: "Celery, асинхронні задачі та черги",
    31: "Веб-роутинг, NGINX та моніторинг",
    32: "CI-CD, автоматизація розробки",
    33: "Деплой, продакшн-налаштування",
    34: "Інтеграція фронтенду та фінальний проєкт",
}


def main() -> None:
    """Зібрати PDF для кожного уроку."""
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=True)
    only = {int(arg) for arg in sys.argv[2:]}
    for n, topic in TOPICS.items():
        if only and n not in only:
            continue
        lesson = Path(rf"D:\PY\Урок {n}")
        files = {
            "KONSPEKT.md": f"Урок {n} - {topic} (конспект)",
            "prostymy_slovamy.md": f"Урок {n} - Простими словами",
            "практика/README.md": f"Урок {n} - Практика",
        }
        footer = f"Урок {n} · курс Python · {topic}"
        for rel, title in files.items():
            md_path = lesson / rel
            if not md_path.exists():
                continue
            safe = f"{n}_{rel.replace('/', '_')}"
            html = work / f"{safe}.html"
            pdf_tmp = work / f"{safe}.pdf"
            html.write_text(
                md2pdf.md_to_html(md_path, title, footer), encoding="utf-8"
            )
            md2pdf.html_to_pdf(html, pdf_tmp)
            data = pdf_tmp.read_bytes()
            target = lesson / f"{title}.pdf"
            target.write_bytes(data)
            pages = data.count(b"/Type /Page") - data.count(b"/Type /Pages")
            print(f"{target.name}: {len(data) // 1024} КБ, {pages} стор.")


if __name__ == "__main__":
    main()
