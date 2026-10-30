import asyncio
import time

import django
from django.conf import settings

settings.configure(
    INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3',
                           'NAME': 'demo.sqlite3'}},
)
django.setup()

from asgiref.sync import async_to_sync, sync_to_async  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.core.management import call_command  # noqa: E402


def slow_report(name: str) -> str:
    """Звіт."""
    time.sleep(1)
    return f'{name}: {User.objects.count()} користувачів'


@sync_to_async
def get_usernames() -> list[str]:
    """Імена."""
    return list(User.objects.values_list('username', flat=True))


async def orm_in_async() -> None:
    """Помилка."""
    try:
        User.objects.count()
    except Exception as ex:
        print(type(ex).__name__, '-', ex)


async def wrapped() -> None:
    """Обгортка."""
    count = await sync_to_async(User.objects.count)()
    print('sync_to_async:', count)
    print('декоратор:', await get_usernames())
    print('async ORM:', await User.objects.acount())


async def parallel(thread_sensitive: bool) -> None:
    """Паралельно."""
    start = time.perf_counter()
    report = sync_to_async(slow_report, thread_sensitive=thread_sensitive)
    await asyncio.gather(report('a'), report('b'))
    print(f'thread_sensitive={thread_sensitive}:',
          f'{time.perf_counter() - start:.1f} с')


async def fetch_total() -> int:
    """Сума."""
    await asyncio.sleep(0.1)
    return 42


if __name__ == '__main__':
    call_command('migrate', verbosity=0)
    User.objects.get_or_create(username='admin')
    asyncio.run(orm_in_async())
    asyncio.run(wrapped())
    asyncio.run(parallel(True))
    asyncio.run(parallel(False))
    print('async_to_sync:', async_to_sync(fetch_total)())
