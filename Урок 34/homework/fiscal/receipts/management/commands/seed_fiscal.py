from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from receipts.models import CashRegister


class Command(BaseCommand):
    help = "Створює каси, групи та користувачів"

    registers = [
        ("001", "Магазин Київ", False),
        ("002", "Магазин Львів", False),
        ("online", "Склад сайту", False),
        ("site", "Інтернет-магазин", True),
    ]

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        """Заповнення."""
        for code, name, auto_shift in self.registers:
            CashRegister.objects.get_or_create(
                code=code, defaults={"name": name, "auto_shift": auto_shift}
            )
        self.add_user("store", settings.STORE_PASSWORD, ["add_receipt"])
        self.add_user(
            "manager",
            settings.MANAGER_PASSWORD,
            ["view_receipt", "change_receipt", "view_shift"],
        )
        self.stdout.write(
            self.style.SUCCESS(f"Кас: {CashRegister.objects.count()}")
        )

    def add_user(
        self, username: str, password: str, codenames: list[str]
    ) -> None:
        """Група і користувач."""
        group, _ = Group.objects.get_or_create(name=username)
        group.permissions.set(
            Permission.objects.filter(codename__in=codenames)
        )
        if not password:
            self.stdout.write(f"Немає пароля для {username}")
            return
        user, _ = get_user_model().objects.get_or_create(username=username)
        user.set_password(password)
        user.save()
        user.groups.add(group)
