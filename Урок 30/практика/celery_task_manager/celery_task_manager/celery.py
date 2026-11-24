import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

broker_url = os.getenv("CELERY_BROKER_URL")
result_backend = os.getenv("CELERY_RESULT_BACKEND")

app = Celery("celery_task_manager", broker=broker_url, backend=result_backend)
app.conf.update(
    timezone="Europe/Kyiv",
    enable_utc=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    result_expires=3600,
    imports=(
        "tasks.email_tasks",
        "tasks.order_tasks",
        "tasks.report_tasks",
        "tasks.maintenance_tasks",
    )
)
