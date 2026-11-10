from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BookListView, BookCreateView, BookDetailView, BookViewSet

router = DefaultRouter()
router.register(r'books', BookViewSet, basename='book')

urlpatterns = [
    path('', include(router.urls)),
    path('generics/books/', BookListView.as_view(), name='book_list'),
    path('generics/books/create/', BookCreateView.as_view(), name='book_create'),
    path('generics/books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
