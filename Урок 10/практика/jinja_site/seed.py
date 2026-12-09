"""Тестові дані: суперкористувач admin/secret і три пости. Запуск: python seed.py"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jinja_site.settings")
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402

from blog.models import Post  # noqa: E402

User = get_user_model()

admin, created = User.objects.get_or_create(
    username="admin", defaults={"is_staff": True, "is_superuser": True}
)
if created:
    admin.set_password("secret")
    admin.save()
    print("створено суперкористувача admin / secret")

if not Post.objects.exists():
    Post.objects.create(
        title="Привіт, Django", body="Перший пост із seed.py — Jinja2 замість DTL", author=admin,
        is_published=True,
    )
    Post.objects.create(
        title="Що таке MTV", body="Model — Template — View", author=admin,
        is_published=True,
    )
    Post.objects.create(title="Чернетка", body="Ще не готово", author=admin)
    print("створено 3 пости")

print("постів у базі:", Post.objects.count())
