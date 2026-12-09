import asyncio

from fastapi import FastAPI, Response, status

app = FastAPI(title="Три ендпоінти (async)", version="1.0.0")


@app.get("/")
async def index() -> dict[str, str]:
    """1"""
    return {"message": "Привіт, FastAPI!"}


@app.get("/about")
async def about() -> dict[str, str | int]:
    """2"""
    await asyncio.sleep(0.5)
    return {"author": "Ігор", "lesson": 7, "topic": "FastAPI"}


@app.get("/empty", status_code=status.HTTP_204_NO_CONTENT)
async def empty() -> Response:
    """3"""
    return Response(status_code=status.HTTP_204_NO_CONTENT)
