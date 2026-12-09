from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .caching import clear_book_cache, clear_pages_cache
from .models import Book, Category


@receiver([post_save, post_delete], sender=Book)
def book_changed(sender, instance: Book, **kwargs) -> None:
    """Книга змінилась."""
    clear_book_cache(instance.pk)
    clear_pages_cache()


@receiver([post_save, post_delete], sender=Category)
def category_changed(sender, instance: Category, **kwargs) -> None:
    """Категорія змінилась."""
    for pk in instance.books.values_list("pk", flat=True):
        clear_book_cache(pk)
    clear_pages_cache()
