from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Post


class JinjaViewsTest(TestCase):
    def setUp(self) -> None:
        user = get_user_model().objects.create_user("ihor", password="secret")
        Post.objects.create(
            title="Перший", body="три слова тут", author=user, is_published=True
        )
        Post.objects.create(title="Чернетка", author=user)

    def test_list_uses_jinja2(self) -> None:
        response = self.client.get(reverse("blog:post_list"))
        self.assertContains(response, "Перший")
        self.assertContains(response, "3 сл.")
        self.assertContains(response, "№1 з 1")
        self.assertNotContains(response, "Чернетка")

    def test_detail_404_for_draft(self) -> None:
        draft = Post.objects.get(title="Чернетка")
        response = self.client.get(reverse("blog:post_detail", args=[draft.pk]))
        self.assertEqual(response.status_code, 404)
