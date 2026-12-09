from django.db import migrations, models

from shop.covers import BOOK_COVERS


def fill_covers(apps, schema_editor) -> None:
    """Обкладинки."""
    Book = apps.get_model("shop", "Book")
    for title, url in BOOK_COVERS.items():
        Book.objects.filter(title=title, cover_url="").update(cover_url=url)


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0003_alter_book_options_alter_category_options_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="book",
            name="cover_url",
            field=models.URLField(blank=True, verbose_name="обкладинка"),
        ),
        migrations.RunPython(fill_covers, migrations.RunPython.noop),
    ]
