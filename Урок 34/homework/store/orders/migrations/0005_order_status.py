from django.db import migrations, models
from django.db.models import Q


def fill_status(apps, schema_editor) -> None:
    """Статус старих замовлень."""
    orders = apps.get_model("orders", "Order").objects
    orders.filter(paid=True).update(status="paid")
    orders.filter(issued_at__isnull=False).update(status="done")
    sold_at_pos = Q(sale__channel="pos", pickup__isnull=False)
    orders.filter(sold_at_pos, sale__payments__method="cash").update(
        payment="cash"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0004_pickup"),
        ("sales", "0002_fiscal"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="payment",
            field=models.CharField(
                choices=[("card", "карткою"), ("cash", "готівкою")],
                default="card",
                max_length=10,
                verbose_name="вид оплати",
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="status",
            field=models.CharField(
                choices=[
                    ("new", "нове"),
                    ("paid", "оплачене"),
                    ("sent", "у кур'єра"),
                    ("done", "видане"),
                    ("canceled", "скасоване"),
                ],
                db_index=True,
                default="new",
                max_length=10,
                verbose_name="статус",
            ),
        ),
        migrations.AlterField(
            model_name="order",
            name="problem",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Поверніть гроші: товару вже немає, замовлення "
                    "скасовано або оплачено двічі"
                ),
                verbose_name="проблемне",
            ),
        ),
        migrations.RunPython(fill_status, migrations.RunPython.noop),
    ]
