
from fastapi import FastAPI, Response, status

app = FastAPI(title="Три ендпоінти", version="1.0.0")


@app.get("/")
def index() -> dict[str, str]:
    """Перший"""
    return {"message": "Привіт, FastAPI!"}


@app.get("/about")
def about() -> dict[str, str | int]:
    """Другий: дані про автора."""
    return {"author": "Ігор", "lesson": 7, "topic": "FastAPI"}


@app.get("/empty", status_code=status.HTTP_204_NO_CONTENT)
def empty() -> Response:
    """Третій: порожній — статус 204 і жодного тіла."""
    return Response(status_code=status.HTTP_204_NO_CONTENT)
