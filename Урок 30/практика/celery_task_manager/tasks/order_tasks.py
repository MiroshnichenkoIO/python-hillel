import time
from celery_task_manager.celery import app


@app.task
def process_order(order_id):
    print(f"Processing order #{order_id}")
    time.sleep(3)
    print(f"Order #{order_id} completed")
    return {
        "order_id": order_id,
        "status": "processed",
    }
