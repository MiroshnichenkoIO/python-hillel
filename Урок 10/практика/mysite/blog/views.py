from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render

from .models import Post


def hello(request: HttpRequest) -> HttpResponse:
    """Найпростіший view: функція отримує request, повертає response."""
    return HttpResponse("Привіт з Django!")


def post_list(request: HttpRequest) -> HttpResponse:
    """Список опублікованих постів через шаблон."""
    posts = Post.objects.filter(is_published=True).select_related("author")
    return render(request, "blog/post_list.html", {"posts": posts})


def post_detail(request: HttpRequest, pk: int) -> HttpResponse:
    """Один пост за первинним ключем; 404, якщо немає."""
    post = get_object_or_404(Post, pk=pk, is_published=True)
    return render(request, "blog/post_detail.html", {"post": post})


def post_list_json(request: HttpRequest) -> JsonResponse:
    """Те саме, але JSON — місток до FastAPI з уроку 7."""
    posts = Post.objects.filter(is_published=True).values(
        "id", "title", "author__username", "created_at"
    )
    return JsonResponse(list(posts), safe=False)
