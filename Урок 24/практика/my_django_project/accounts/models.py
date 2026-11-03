from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Custom user"""

    def save(self, *args, **kwargs):
        self.email = self.email.lower()
        super().save(*args, **kwargs)
