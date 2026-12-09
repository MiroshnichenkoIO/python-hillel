from django.conf import settings
from django.db import models


class Post(models.Model):
    """Публікація блогу: та сама модель, що в mysite."""

    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title

    def word_count(self) -> int:
        """Метод із логікою — у Jinja2 його можна викликати з шаблону."""
        return len(self.body.split())
