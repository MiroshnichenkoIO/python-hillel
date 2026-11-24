from celery_task_manager.celery import app

print(f"Celery: {app.main}")
print(f"Broker: {app.main}")
print(f"Backend: {app.main}")
print(f"Time: {app.main}")
