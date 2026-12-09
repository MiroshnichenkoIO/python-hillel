from django import template
from django.db.models import QuerySet

from my_app.models import Article

register = template.Library()


@register.filter(name="cut_words")
def cut_words(value: str, num_words: int = 5) -> str:
    """Перші слова."""
    words = str(value or "").split()
    num_words = int(num_words)
    if len(words) > num_words:
        return " ".join(words[:num_words]) + "..."
    return " ".join(words)


@register.simple_tag
def total_articles_count() -> int:
    """Кількість статей."""
    return Article.objects.count()


@register.inclusion_tag("my_app/components/latest_articles.html")
def show_latest_articles(count: int = 5) -> dict[str, QuerySet]:
    """Останні статті."""
    articles = Article.objects.order_by("-created_at")[:count]
    return {"articles": articles}
