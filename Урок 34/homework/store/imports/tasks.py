from celery import shared_task

from .models import ImportBatch
from .services import process_batches


@shared_task
def process_source(source: str) -> int:
    """Обробити пакети джерела."""
    return process_batches(source)


@shared_task
def process_waiting() -> list[str]:
    """Обробити забуті пакети."""
    waiting = ImportBatch.objects.filter(status=ImportBatch.Status.WAITING)
    sources = sorted(set(waiting.values_list("source", flat=True)))
    for source in sources:
        process_source.delay(source)
    return sources
