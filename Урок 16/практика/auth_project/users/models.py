from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import CustomUserManager


class CustomUser(AbstractUser):
    """Користувач."""

    email = models.EmailField(verbose_name='Email', max_length=100, unique=True)
    phone_number = models.CharField(
        verbose_name='Phone number',
        max_length=20,
        unique=True,
        blank=True,
        null=True,
    )
    is_verified = models.BooleanField(default=False, verbose_name='Verified')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['phone_number']

    objects = CustomUserManager()

    def __str__(self) -> str:
        return self.email
