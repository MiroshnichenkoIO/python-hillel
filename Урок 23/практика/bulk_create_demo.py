import asyncio
import time

import django
from django.conf import settings

settings.configure(
    INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3',
                           'NAME': 'bulk_demo.sqlite3'}},
)
django.setup()

from django.contrib.auth.models import Group  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connection, reset_queries  # noqa: E402
from django.db.models.signals import post_save  # noqa: E402

settings.DEBUG = True
N = 1000


def on_save(sender, instance, created, **kwargs) -> None:
    """Сигнал."""
    on_save.calls += 1


on_save.calls = 0
post_save.connect(on_save, sender=Group)


def measure(title: str, func) -> None:
    """Замір."""
    Group.objects.all().delete()
    on_save.calls = 0
    reset_queries()
    start = time.perf_counter()
    func()
    print(f'{title}: {time.perf_counter() - start:.2f} с,',
          f'запитів {len(connection.queries)},',
          f'сигналів {on_save.calls},',
          f'у базі {Group.objects.count()}')


def one_by_one() -> None:
    """По одному."""
    for i in range(N):
        Group.objects.create(name=f'g{i}')


def bulk() -> None:
    """Пачкою."""
    groups = [Group(name=f'g{i}') for i in range(N)]
    created = Group.objects.bulk_create(groups)
    print('pk першого:', created[0].pk)


def bulk_batch() -> None:
    """Пачками по 100."""
    Group.objects.bulk_create(
        [Group(name=f'g{i}') for i in range(N)], batch_size=100)


def ignore() -> None:
    """Дублікати."""
    Group.objects.create(name='g0')
    Group.objects.bulk_create(
        [Group(name=f'g{i}') for i in range(3)], ignore_conflicts=True)


async def async_bulk() -> None:
    """Async."""
    await Group.objects.abulk_create([Group(name='a1'), Group(name='a2')])


if __name__ == '__main__':
    call_command('migrate', verbosity=0)
    measure('create у циклі', one_by_one)
    measure('bulk_create', bulk)
    measure('bulk_create batch_size=100', bulk_batch)
    measure('ignore_conflicts', ignore)
    measure('abulk_create', lambda: asyncio.run(async_bulk()))
