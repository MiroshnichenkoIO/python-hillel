import time
from celery.result import AsyncResult
from celery_task_manager.celery import app
from tasks.report_tasks import generate_report


def main() -> None:
    """Два звіти."""
    task_ids = {
        "sales": generate_report.delay("sales").id,
        "orders": generate_report.delay("orders").id,
    }
    for name, task_id in task_ids.items():
        print(f"{name} task ID: {task_id}")

    tasks = {
        name: AsyncResult(task_id, app=app)
        for name, task_id in task_ids.items()
    }
    while not all(task.ready() for task in tasks.values()):
        for name, task in tasks.items():
            print(f"{name}: {task.state}")
        print("---")
        time.sleep(1)

    print("\nTasks finished")
    for name, task in tasks.items():
        print(f"\n{name}")
        print(f"State: {task.state}")
        print(f"Successful: {task.successful()}")
        print(f"Finished at: {task.date_done}")
        print(f"Result: {task.result}")

    first = min(tasks, key=lambda name: tasks[name].date_done)
    print(f"\nFirst finished: {first} ({task_ids[first]})")


if __name__ == "__main__":
    main()
