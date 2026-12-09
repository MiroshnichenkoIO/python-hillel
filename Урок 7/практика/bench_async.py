"""Шле по три одночасні запити на кожен маршрут і міряє час.

Сервер піднімати не треба: httpx ходить у застосунок напряму через ASGI.

Запуск:
    python bench_async.py
"""

import asyncio
import time

import httpx

from app_async import app


async def measure(client: httpx.AsyncClient, path: str, count: int = 3) -> None:
    """Робить count одночасних запитів і друкує загальний час."""
    started = time.perf_counter()
    responses = await asyncio.gather(*(client.get(path) for _ in range(count)))
    elapsed = time.perf_counter() - started

    threads = {response.json()["thread"] for response in responses}
    print(f"{path:<16} {count} запитів за {elapsed:.2f} с, потоків: {len(threads)}")


async def main() -> None:
    """Проганяє всі три маршрути по черзі."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await measure(client, "/async-sleep")
        await measure(client, "/sync-sleep")
        await measure(client, "/async-blocking")


if __name__ == "__main__":
    asyncio.run(main())
