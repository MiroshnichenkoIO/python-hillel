from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


def test_view(request: HttpRequest) -> HttpResponse:
    return HttpResponse("Hello from my_app!")


def test_view_2(request: HttpRequest) -> HttpResponse:
    context = {
        "title": "Перша сторінка на шаблоні",
        "items": ["Model", "Template", "View"],
    }
    return render(request, "index.html", context)
