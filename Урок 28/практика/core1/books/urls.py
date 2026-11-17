from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BookListView, BookCreateView, BookDetailView, BookViewSet, LibraryStatsAPIView

router = DefaultRouter()
router.register(r'books', BookViewSet, basename='book')

urlpatterns = [
    path('', include(router.urls)),
    path('stats/', LibraryStatsAPIView.as_view(), name='library-stats'),
    # path('books/', BookListView.as_view(), name='book_list'),
    # path('books/create/', BookCreateView.as_view(), name='book_create'),
    # path('books/<int:pk>/', BookDetailView.as_view(), name='book_detail'),
]
