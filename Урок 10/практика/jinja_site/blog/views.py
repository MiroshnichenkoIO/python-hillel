from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from .models import Post


def post_list(request: HttpRequest) -> HttpResponse:
    """render() той самий — бекенд обирає Django за списком TEMPLATES."""
    posts = Post.objects.filter(is_published=True).select_related("author")
    return render(request, "blog/post_list.html", {"posts": posts})


def post_detail(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk, is_published=True)
    return render(request, "blog/post_detail.html", {"post": post})
