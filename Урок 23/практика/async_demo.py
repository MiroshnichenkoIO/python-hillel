import asyncio
import time


def sync_task(name: str, seconds: float) -> str:
    """Синхронна задача."""
    time.sleep(seconds)
    return f'{name} готово'


async def async_task(name: str, seconds: float) -> str:
    """Асинхронна задача."""
    await asyncio.sleep(seconds)
    return f'{name} готово'


def run_sync() -> None:
    """Послідовно."""
    start = time.perf_counter()
    results = [sync_task('лист', 1), sync_task('stripe', 1),
               sync_task('склад', 1)]
    print(results, f'{time.perf_counter() - start:.1f} с')


async def run_async() -> None:
    """Паралельно."""
    start = time.perf_counter()
    results = await asyncio.gather(
        async_task('лист', 1),
        async_task('stripe', 1),
        async_task('склад', 1),
    )
    print(results, f'{time.perf_counter() - start:.1f} с')


async def bad_task(name: str, seconds: float) -> str:
    """Погана задача."""
    time.sleep(seconds)
    return f'{name} готово'


async def run_bad() -> None:
    """Заблоковано."""
    start = time.perf_counter()
    await asyncio.gather(bad_task('лист', 1), bad_task('stripe', 1))
    print('time.sleep в async:', f'{time.perf_counter() - start:.1f} с')


async def run_blocking() -> None:
    """Блокування."""
    start = time.perf_counter()
    await asyncio.gather(
        asyncio.to_thread(sync_task, 'лист', 1),
        asyncio.to_thread(sync_task, 'stripe', 1),
    )
    print('to_thread:', f'{time.perf_counter() - start:.1f} с')


if __name__ == '__main__':
    run_sync()
    print(async_task('лист', 1))
    asyncio.run(run_async())
    asyncio.run(run_bad())
    asyncio.run(run_blocking())
