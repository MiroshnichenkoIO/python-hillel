from celery_task_manager.celery import app


@app.task
def cleanup_expired_data():
    print("Starting cleanup task...")
    deleted_records = 25
    print(f"Deleted records: {deleted_records}")
    return {
        "status: "
    }
