from tasks.email_tasks import send_email
from tasks.order_tasks import process_order
from tasks.report_tasks import generate_report


def main():
    print("Submitting tasks to Celery...")
    email_task = send_email.delay(
        "user@example.com",
        "Welcome",
        "Welcome to our course!"
    )

    order_task = process_order.delay(101)
    report_task = generate_report.delay("sales")
    print("Tasks successfully submitted!")
    print(f"Email task ID: {email_task.id}")
    print(f"Order task ID: {order_task.id}")
    print(f"Report task ID: {report_task.id}")


if __name__ == "__main__":
    main()
