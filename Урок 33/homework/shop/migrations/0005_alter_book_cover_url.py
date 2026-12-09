from django.db import migrations, models

from shop.covers import BOOK_COVERS

OLD_COVERS = ["", "https://covers.openlibrary.org/b/id/11215279-L.jpg"]


def update_covers(apps, schema_editor) -> None:
    """Обкладинки зі статики."""
    Book = apps.get_model("shop", "Book")
    for title, url in BOOK_COVERS.items():
        if "://" not in url:
            Book.objects.filter(title=title, cover_url__in=OLD_COVERS).update(
                cover_url=url
            )


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0004_book_cover_url"),
    ]

    operations = [
        migrations.AlterField(
            model_name="book",
            name="cover_url",
            field=models.CharField(
                blank=True, max_length=300, verbose_name="обкладинка"
            ),
        ),
        migrations.RunPython(update_covers, migrations.RunPython.noop),
    ]
