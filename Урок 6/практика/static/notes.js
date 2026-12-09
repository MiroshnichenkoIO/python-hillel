const list = document.getElementById("list");
const form = document.getElementById("note-form");
const input = document.getElementById("text");
const status = document.getElementById("status");
const counter = document.getElementById("counter");

function show(message, isError) {
    status.textContent = message;
    status.className = isError ? "alert alert-danger" : "alert alert-success";
    status.hidden = false;
    setTimeout(() => (status.hidden = true), 2500);
}

function render(notes) {
    list.innerHTML = "";
    counter.textContent = notes.length;

    if (notes.length === 0) {
        list.innerHTML = '<li class="list-group-item text-secondary">Нотаток поки немає</li>';
        return;
    }

    for (const note of notes) {
        const item = document.createElement("li");
        item.className = "list-group-item d-flex justify-content-between align-items-center";
        item.textContent = note.text;

        const button = document.createElement("button");
        button.className = "btn btn-sm btn-outline-danger";
        button.textContent = "Видалити";
        button.addEventListener("click", () => removeNote(note.id));

        item.appendChild(button);
        list.appendChild(item);
    }
}

async function loadNotes() {
    const response = await fetch("/api/notes");
    const notes = await response.json();
    render(notes);
}

async function addNote(text) {
    const response = await fetch("/api/notes", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({text: text}),
    });

    if (!response.ok) {
        const error = await response.json();
        show(error.message, true);
        return;
    }

    const note = await response.json();
    show(`Додано: ${note.text}`, false);
    await loadNotes();
}

async function removeNote(id) {
    await fetch(`/api/notes/${id}`, {method: "DELETE"});
    show("Нотатку видалено", false);
    await loadNotes();
}

form.addEventListener("submit", (event) => {
    event.preventDefault();
    addNote(input.value.trim());
    input.value = "";
    input.focus();
});

document.addEventListener("DOMContentLoaded", loadNotes);
