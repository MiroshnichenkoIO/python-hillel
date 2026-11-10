from rest_framework import generics, viewsets
from rest_framework.throttling import AnonRateThrottle
from .models import Book
from .serializers import BookSerializer


class BookListView(generics.ListAPIView):
    """Ендпоінт для отримання списку всіх книг (GET)"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer


class BookCreateView(generics.CreateAPIView):
    """Ендпоінт для створення нової книги (POST)"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer


class BookDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Ендпоінт для перегляду, оновлення та видалення конкретної книги за ID (GET, PUT, PATCH, DELETE)"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer


class BookViewSet(viewsets.ModelViewSet):
    """ViewSet, який автоматично надає операції: list, create, retrieve, update, partial_update, destroy"""
    queryset = Book.objects.all()
    serializer_class = BookSerializer
