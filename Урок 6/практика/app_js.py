"""Сторінка, яка не перезавантажується: JavaScript спілкується з API."""

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

notes: list[dict[str, str | int]] = [{"id": 1, "text": "прочитати про fetch"}]
next_id = 2


@app.get("/")
def index() -> str:
    """Віддає порожню сторінку — дані підвантажить скрипт."""
    return render_template("js_demo.html")


@app.get("/api/notes")
def api_list():
    """Повертає всі нотатки у форматі JSON."""
    return jsonify(notes)


@app.post("/api/notes")
def api_create():
    """Створює нотатку з JSON, надісланого скриптом."""
    global next_id
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()

    if not text:
        return jsonify(message="Текст не може бути порожнім"), 400

    note = {"id": next_id, "text": text}
    notes.append(note)
    next_id += 1
    return jsonify(note), 201


@app.delete("/api/notes/<int:note_id>")
def api_delete(note_id: int):
    """Видаляє нотатку за ідентифікатором."""
    global notes
    notes = [note for note in notes if note["id"] != note_id]
    return "", 204


if __name__ == "__main__":
    app.run(debug=True, port=5000)
