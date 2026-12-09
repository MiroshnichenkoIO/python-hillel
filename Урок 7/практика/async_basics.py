"""Асинхронність без вебу: корутина, await, event loop і дві різні sleep.

Запуск:
    python async_basics.py
"""

import asyncio
import time


def blocking_wait(name: str, seconds: float) -> str:
    """Звичайна функція: time.sleep зупиняє весь потік."""
    time.sleep(seconds)
    return f"{name} готово за {seconds} с"


async def async_wait(name: str, seconds: float) -> str:
    """Корутина: asyncio.sleep віддає керування циклу подій."""
    await asyncio.sleep(seconds)
    return f"{name} готово за {seconds} с"


def run_sync() -> float:
    """Три очікування по черзі: час складається."""
    started = time.perf_counter()
    for name in ("кава", "чай", "какао"):
        blocking_wait(name, 1)
    return time.perf_counter() - started


async def run_async_sequential() -> float:
    """await по черзі — теж послідовно, виграшу немає."""
    started = time.perf_counter()
    for name in ("кава", "чай", "какао"):
        await async_wait(name, 1)
    return time.perf_counter() - started


async def run_async_parallel() -> float:
    """gather запускає всі три одразу: час дорівнює найдовшому."""
    started = time.perf_counter()
    await asyncio.gather(
        async_wait("кава", 1),
        async_wait("чай", 1),
        async_wait("какао", 1),
    )
    return time.perf_counter() - started


async def run_blocking_inside_async() -> float:
    """Пастка: time.sleep усередині корутини вбиває всю асинхронність."""
    started = time.perf_counter()

    async def wrong(name: str) -> str:
        time.sleep(1)  # блокує цикл подій, поки триває
        return name

    await asyncio.gather(wrong("кава"), wrong("чай"), wrong("какао"))
    return time.perf_counter() - started


async def main() -> None:
    """Показує чотири варіанти поруч."""
    print(f"1. sync по черзі:            {run_sync():.2f} с")
    print(f"2. async по черзі:           {await run_async_sequential():.2f} с")
    print(f"3. async через gather:       {await run_async_parallel():.2f} с")
    print(f"4. time.sleep у корутині:    {await run_blocking_inside_async():.2f} с")

    coroutine = async_wait("тест", 0)
    print(f"\nasync_wait(...) повертає {type(coroutine).__name__}, а не рядок")
    print(f"після await:             {await coroutine}")


if __name__ == "__main__":
    asyncio.run(main())
