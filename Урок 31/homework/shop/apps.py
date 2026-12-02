from django.apps import AppConfig


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'

    def ready(self) -> None:
        """Сигнали."""
        from . import signals  # noqa: F401
