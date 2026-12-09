"""Один интерфейс — две реализации: синхронная и асинхронная.

Имитируем поход клиента на сервер: запрос идёт 0.3 секунды.
"""

import asyncio
import time
from abc import ABC, abstractmethod

DELAY = 0.3
URLS = ("/users", "/orders", "/goods")


class Fetcher(ABC):
    """Интерфейс клиента: умеет сходить по адресу и принести ответ."""

    @abstractmethod
    def fetch_all(self, paths: tuple[str, ...]) -> list[str]:
        """Забрать ответы по всем адресам."""


class SyncFetcher(Fetcher):
    """Синхронный клиент: стоит и ждёт каждый ответ по очереди."""

    def fetch(self, path: str) -> str:
        """Сходить на сервер и дождаться ответа."""
        time.sleep(DELAY)
        return f"ответ {path}"

    def fetch_all(self, paths: tuple[str, ...]) -> list[str]:
        """Обойти адреса один за другим."""
        return [self.fetch(path) for path in paths]


class AsyncFetcher(Fetcher):
    """Асинхронный клиент: пока ждёт один ответ, отправляет остальные."""

    async def fetch(self, path: str) -> str:
        """Отправить запрос и отдать управление на время ожидания."""
        await asyncio.sleep(DELAY)
        return f"ответ {path}"

    def fetch_all(self, paths: tuple[str, ...]) -> list[str]:
        """Запустить все запросы разом и дождаться всех."""
        return asyncio.run(self._gather(paths))

    async def _gather(self, paths: tuple[str, ...]) -> list[str]:
        """Собрать результаты всех запросов."""
        return await asyncio.gather(*(self.fetch(path) for path in paths))


def measure(fetcher: Fetcher) -> None:
    """Замерить, сколько заняли три запроса у этой реализации."""
    start = time.perf_counter()
    results = fetcher.fetch_all(URLS)
    spent = time.perf_counter() - start
    print(f"{type(fetcher).__name__:<13} {spent:.2f} с  {results}")


def main() -> None:
    """Сравнить две реализации одного интерфейса."""
    for fetcher in (SyncFetcher(), AsyncFetcher()):
        measure(fetcher)


if __name__ == "__main__":
    main()
