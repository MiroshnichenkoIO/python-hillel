import time
from celery_task_manager.celery import app


@app.task
def send_email(email, subject, message):
    print(f"Preparing email for: {email}")
    time.sleep(5)
    print(f"Email sent to: {email}")
    print(f"Subject: {subject}")
    print(f"Message: {message}")
    return {
        "status": "success",
        "email": email,
        "subject": subject,
    }


send_email("user@example.com", "Welcome", "Welcome to our course!")
send_email.delay("user@example.com", "Welcome", "Welcome to our course!")
send_email.apply_async(
    args=(
        "user@example.com", "Welcome", "Welcome to our course!"
    )
)
