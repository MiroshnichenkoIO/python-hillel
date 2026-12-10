from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class SalesConfig(AppConfig):
    """Застосунок продажів."""

    name = "sales"
    verbose_name = _("Продажі")
