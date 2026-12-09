"""Точка збірки: lifespan, middleware, CORS і підключення роутерів.

Запуск із папки «практика»:
    uvicorn shop_api.main:app --reload
"""

import time
from contextlib import asynccontextmanager
from typing import AsyncIterator, Awaitable, Callable

from fastapi import BackgroundTasks, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from .routers import orders, products


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Код до yield — старт застосунку, після yield — зупинка."""
    print("[lifespan] застосунок стартує: тут відкривають з'єднання з базою")
    yield
    print("[lifespan] застосунок зупиняється: тут їх закривають")


app = FastAPI(
    title="Магазин",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_timing(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Проміжний шар: виконується навколо кожного запиту."""
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = f"{time.perf_counter() - started:.4f}"
    return response


def write_log(message: str) -> None:
    """Повільна робота, заради якої не варто тримати клієнта."""
    with open("shop.log", "a", encoding="utf-8") as log:
        log.write(f"{message}\n")


@app.get("/")
def index(background: BackgroundTasks) -> dict[str, str]:
    """Відповідь іде одразу, запис у файл — після неї."""
    background.add_task(write_log, "хтось зайшов на головну")
    return {"service": "shop", "docs": "/docs"}


app.include_router(products.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
