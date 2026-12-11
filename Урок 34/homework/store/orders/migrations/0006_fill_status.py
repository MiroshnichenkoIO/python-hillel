from django.db import migrations


def fill_status(apps, schema_editor) -> None:
    """Статус старих замовлень."""
    orders = apps.get_model("orders", "Order").objects.filter(status="new")
    orders.filter(issued_at__isnull=False).update(status="done")
    orders.filter(paid=True).update(status="paid")


class Migration(migrations.Migration):
    dependencies = [("orders", "0005_order_status")]

    operations = [
        migrations.RunPython(fill_status, migrations.RunPython.noop),
    ]
