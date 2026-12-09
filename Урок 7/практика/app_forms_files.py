"""Форми, файли, заголовки й cookie — те, що приходить не в JSON.

Запуск:
    uvicorn app_forms_files:app --reload
Потрібен пакет python-multipart (уже встановлений).
"""

from typing import Annotated

from fastapi import Cookie, FastAPI, File, Form, Header, UploadFile
from fastapi.responses import HTMLResponse

app = FastAPI(title="Форми та файли")

PAGE = """
<!DOCTYPE html>
<html lang="uk">
<head><meta charset="utf-8"><title>Форма</title></head>
<body>
  <form action="/login" method="post">
    <input name="username" placeholder="Ім'я">
    <input name="password" type="password" placeholder="Пароль">
    <button type="submit">Увійти</button>
  </form>

  <form action="/upload" method="post" enctype="multipart/form-data">
    <input name="file" type="file">
    <button type="submit">Надіслати файл</button>
  </form>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def form_page() -> str:
    """Звичайний HTML — FastAPI вміє віддавати не тільки JSON."""
    return PAGE


@app.post("/login")
def login(
    username: Annotated[str, Form(min_length=2)],
    password: Annotated[str, Form(min_length=4)],
) -> dict[str, str]:
    """Дані форми — це не JSON: для них окремий тип Form."""
    return {"user": username, "password_length": str(len(password))}


@app.post("/upload")
async def upload(file: Annotated[UploadFile, File()]) -> dict[str, str | int]:
    """UploadFile читається асинхронно і не тримає весь файл у пам'яті."""
    content = await file.read()
    return {
        "filename": file.filename or "",
        "content_type": file.content_type or "",
        "size": len(content),
    }


@app.get("/whoami")
def whoami(
    user_agent: Annotated[str | None, Header()] = None,
    session: Annotated[str | None, Cookie()] = None,
) -> dict[str, str | None]:
    """Заголовки й cookie оголошуються так само, як інші параметри."""
    return {"user_agent": user_agent, "session": session}
