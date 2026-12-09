from django import template
from django.db.models import QuerySet

from my_app.models import Article

register = template.Library()


@register.simple_tag
def total_articles() -> int:
    """Кількість статей."""
    return Article.objects.count()


@register.simple_tag
def latest_articles(count: int = 3) -> QuerySet:
    """Останні статті."""
    return Article.objects.order_by("-created_at")[:count]


@register.filter
def reading_time(text: str, speed: int = 200) -> int:
    """Час читання."""
    words = len(str(text).split())
    return max(1, round(words / speed))


@register.inclusion_tag("my_app/tags/latest_articles.html")
def show_latest_articles(count: int = 3) -> dict:
    """Блок статей."""
    articles = Article.objects.order_by("-created_at")[:count]
    return {"articles": articles}
