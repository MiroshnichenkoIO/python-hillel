from django.contrib.auth.base_user import BaseUserManager


class CustomUserManager(BaseUserManager):
    """Менеджер користувачів."""

    use_in_migrations = True

    def create_user(self, email: str, password: str | None = None,
                    **extra_fields):
        """Звичайний користувач."""
        if not email:
            raise ValueError("Email обов'язковий")
        email = self.normalize_email(email)
        extra_fields.setdefault("username", email)
        if not extra_fields.get("phone_number"):
            extra_fields["phone_number"] = None
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None,
                         **extra_fields):
        """Суперкористувач."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Суперкористувач має бути is_staff і is_superuser")
        return self.create_user(email, password, **extra_fields)
