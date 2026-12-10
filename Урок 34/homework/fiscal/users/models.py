from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _


class CustomUser(AbstractUser):
    """Користувач."""

    class Meta:
        verbose_name = _("користувач")
        verbose_name_plural = _("користувачі")
