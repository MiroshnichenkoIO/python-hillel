"""Три маршрути, які чекають одну секунду, — але по-різному.

Запуск сервера:
    uvicorn app_async:app --reload
Вимірювання без сервера:
    python bench_async.py
"""

import asyncio
import threading
import time

from fastapi import FastAPI

app = FastAPI(title="def проти async def")


def current_thread() -> str:
    """Ім'я та номер потоку — щоб побачити, де саме виконався обробник."""
    thread = threading.current_thread()
    return f"{thread.name}-{thread.ident}"


@app.get("/async-sleep")
async def async_sleep() -> dict[str, str]:
    """async def + await: на час очікування цикл подій бере інший запит."""
    await asyncio.sleep(1)
    return {"kind": "async-sleep", "thread": current_thread()}


@app.get("/sync-sleep")
def sync_sleep() -> dict[str, str]:
    """Звичайний def: FastAPI сам виносить його в окремий потік."""
    time.sleep(1)
    return {"kind": "sync-sleep", "thread": current_thread()}


@app.get("/async-blocking")
async def async_blocking() -> dict[str, str]:
    """Пастка: блокуючий виклик усередині async def зупиняє весь сервер."""
    time.sleep(1)
    return {"kind": "async-blocking", "thread": current_thread()}
