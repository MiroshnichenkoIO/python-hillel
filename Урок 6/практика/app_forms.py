"""Форма і атрибут action: чотири варіанти на одній сторінці."""

from flask import Flask, redirect, render_template, request, url_for

app = Flask(__name__)

notes: list[str] = []


@app.get("/")
def index() -> str:
    """Показує сторінку з формами."""
    return render_template("forms.html", notes=notes)


@app.post("/")
def index_post() -> str:
    """Обробляє форму з порожнім action — вона стукає сюди ж."""
    text = request.form.get("text", "").strip()
    if text:
        notes.append(text)
    return render_template("forms.html", notes=notes, message="Додано без перенаправлення")


@app.get("/search")
def search() -> str:
    """Приймає дані GET-форми з рядка адреси."""
    query = request.args.get("query", "").strip()
    found = [note for note in notes if query.lower() in note.lower()]
    return render_template(
        "forms.html",
        notes=notes,
        query=query,
        found=len(found),
    )


@app.post("/notes")
def add_note():
    """Додає нотатку і перенаправляє на головну (шаблон PRG)."""
    text = request.form.get("text", "").strip()
    if text:
        notes.append(text)
    return redirect(url_for("index"))


@app.post("/upload")
def upload() -> str:
    """Приймає файл і показує його розмір, нічого не зберігаючи."""
    document = request.files.get("document")
    if document is None or not document.filename:
        return render_template("forms.html", notes=notes, message="Файл не обрано")

    size = len(document.read())
    return render_template(
        "forms.html",
        notes=notes,
        message=f"Отримано {document.filename}, {size} байт",
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
