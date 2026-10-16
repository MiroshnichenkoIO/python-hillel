from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Користувачі."""

    list_display = ["email", "username", "phone_number", "is_verified"]
    fieldsets = UserAdmin.fieldsets + (
        ("Додатково", {"fields": ("phone_number", "is_verified")}),
    )
    add_fieldsets = (
        (None, {"fields": ("email", "username", "phone_number",
                           "password1", "password2")}),
    )
    ordering = ["email"]
