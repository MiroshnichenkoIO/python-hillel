from django.contrib.auth.models import Group, Permission
from django.test import Client, TestCase
from django.urls import reverse

from .models import CustomUser


class AuthTests(TestCase):
    """Авторизація."""

    def setUp(self) -> None:
        """Дані."""
        managers = Group.objects.create(name="Менеджери")
        managers.permissions.add(
            Permission.objects.get(codename="add_product")
        )
        manager = CustomUser.objects.create_user("manager", "", "pass12345")
        manager.groups.add(managers)
        CustomUser.objects.create_user("buyer", password="pass12345")

    def test_guest_redirect(self) -> None:
        """Гість."""
        response = self.client.get(reverse("shop:product_create"))
        self.assertRedirects(response, "/users/login/?next=/products/add/")

    def test_buyer_forbidden(self) -> None:
        """Покупець."""
        self.client.login(username="buyer", password="pass12345")
        response = self.client.get(reverse("shop:product_create"))
        self.assertEqual(response.status_code, 403)

    def test_manager_allowed(self) -> None:
        """Менеджер."""
        self.client.login(username="manager", password="pass12345")
        response = self.client.get(reverse("shop:product_create"))
        self.assertEqual(response.status_code, 200)

    def test_register(self) -> None:
        """Реєстрація."""
        response = self.client.post(
            reverse("users:register"),
            {"username": "Ihor", "password": "pass-7777"},
        )
        self.assertRedirects(response, reverse("shop:product_list"))
        user = CustomUser.objects.get(username="Ihor")
        self.assertTrue(user.check_password("pass-7777"))
        self.assertTrue(user.groups.filter(name="Покупці").exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_register_full(self) -> None:
        """Усі поля."""
        self.client.post(
            reverse("users:register"),
            {
                "username": "Ihor",
                "email": "Ihor@test.ua",
                "phone": "0501112233",
                "password": "pass-7777",
                "password2": "pass-7777",
            },
        )
        user = CustomUser.objects.get(username="Ihor")
        self.assertEqual(user.email, "Ihor@test.ua")
        self.assertEqual(user.phone, "0501112233")

    def test_register_password_mismatch(self) -> None:
        """Паролі різні."""
        response = self.client.post(
            reverse("users:register"),
            {"username": "Ihor", "password": "pass-7777", "password2": "pass"},
        )
        self.assertContains(response, "Паролі не збігаються")
        self.assertFalse(CustomUser.objects.filter(username="Ihor").exists())

    def test_register_weak_password(self) -> None:
        """Слабкий пароль."""
        response = self.client.post(
            reverse("users:register"),
            {"username": "Ihor", "password": "12345"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(username="Ihor").exists())

    def test_register_logged_in(self) -> None:
        """Вже увійшов."""
        self.client.login(username="buyer", password="pass12345")
        response = self.client.get(reverse("users:register"))
        self.assertRedirects(response, reverse("shop:product_list"))

    def test_csrf_failure(self) -> None:
        """Застаріла форма."""
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("users:register"),
            {"username": "Ihor", "password": "pass-7777"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertContains(
            response, "Сторінка застаріла", status_code=403
        )
        self.assertContains(
            response, 'href="/users/register/"', status_code=403
        )

    def test_logout(self) -> None:
        """Вихід."""
        self.client.login(username="buyer", password="pass12345")
        response = self.client.post(reverse("users:logout"))
        self.assertRedirects(response, reverse("shop:product_list"))
