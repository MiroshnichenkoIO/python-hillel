from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Post


class PostViewsTest(TestCase):
    """Тести ходять у окрему тимчасову базу, яку Django створює сам."""

    def setUp(self) -> None:
        user = get_user_model().objects.create_user("ihor", password="secret")
        self.published = Post.objects.create(
            title="Перший", body="Текст", author=user, is_published=True
        )
        Post.objects.create(title="Чернетка", author=user)

    def test_hello(self) -> None:
        response = self.client.get(reverse("blog:hello"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Привіт", response.content.decode())

    def test_list_shows_only_published(self) -> None:
        response = self.client.get(reverse("blog:post_list"))
        self.assertContains(response, "Перший")
        self.assertNotContains(response, "Чернетка")

    def test_detail_404_for_draft(self) -> None:
        draft = Post.objects.get(title="Чернетка")
        response = self.client.get(reverse("blog:post_detail", args=[draft.pk]))
        self.assertEqual(response.status_code, 404)

    def test_json(self) -> None:
        response = self.client.get(reverse("blog:post_list_json"))
        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["author__username"], "ihor")
