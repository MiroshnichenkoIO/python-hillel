"""V — View. У Django це не «вигляд», а обробник запиту (наш контролер)."""

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import Book


def book_list(request):
    """Показує список книг у шаблоні."""
    books = Book.objects.all()
    total = sum(book.price for book in books)
    return render(request, "books/list.html", {"books": books, "total": total})


def book_detail(request, book_id: int):
    """Показує одну книгу або віддає 404."""
    book = get_object_or_404(Book, pk=book_id)
    return render(request, "books/detail.html", {"book": book})


def book_create(request):
    """Створює книгу з даних форми."""
    if request.method == "POST":
        Book.objects.create(
            title=request.POST["title"],
            author=request.POST.get("author", "невідомий"),
            price=request.POST.get("price", 0),
        )
        return redirect("book_list")
    return render(request, "books/form.html")


def book_api(request):
    """Ті самі дані моделі, але у форматі JSON."""
    data = list(Book.objects.values("id", "title", "author", "price"))
    return JsonResponse(data, safe=False)
