from django.db import migrations, models



class Migration(migrations.Migration):
    dependencies = [("orders", "0004_pickup")]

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
    ]
