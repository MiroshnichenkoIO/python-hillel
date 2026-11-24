import time
from datetime import datetime
from celery_task_manager.celery import app


@app.task
def generate_report(report_type):
    print(f"Generating {report_type} report...")
    time.sleep(10)
    report = {
        "report_type": report_type,
        "generated_at": datetime.now().isoformat(),
        "total_orders": 150,
        "total_revenue": 125000,
    }
    print("Report generated successfully.")
    return report
