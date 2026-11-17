from rest_framework import generics, viewsets, status
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from decimal import Decimal, InvalidOperation
from django.db.models import Avg, Count
from django_filters.rest_framework import DjangoFilterBackend
from .models import Book, Category
from .serializers import BookSerializer, BookDetailSerializer
from .filters import BookFilter
from .permissions import IsOwnerOrReadOnly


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
    queryset = Book.objects.order_by("id")
    serializer_class = BookSerializer
    filter_backends = (DjangoFilterBackend,)
    # filterset_fields = ('author', 'price')
    filterset_class = BookFilter
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
    permission_classes = [IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get_serializer_class(self):
        if self.action in ('retrieve', 'create', 'update', 'partial_update'):
            return BookDetailSerializer
        return BookSerializer

    @action(detail=True, methods=['post'])
    def discount(self, request, pk=None):
        book = self.get_object()
        discount_percent = request.data.get('discount_percent')
        if discount_percent is None or discount_percent == "":
            return Response({
                "error": "Please, enter a discount percent"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            discount_percent = Decimal(str(discount_percent))
        except InvalidOperation:
            return Response({
                "error": "Please, enter a valid discount percent"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not discount_percent.is_finite() or not 0 <= discount_percent <= 100:
            return Response({
                "error": "Discount percent must be between 0 and 100"},
                status=status.HTTP_400_BAD_REQUEST
            )

        book.discount = discount_percent
        book.save(update_fields=["discount"])
        book.refresh_from_db()
        return Response(self.get_serializer(book).data)

    @action(detail=True, methods=['patch'])
    def update_price(self, request, pk=None):
        """Зміна ціни книги (PATCH), ціна не може бути від'ємною"""
        book = self.get_object()
        new_price = request.data.get('price')
        if new_price is None or new_price == "":
            return Response({
                "error": "Please, enter a price"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            new_price = Decimal(str(new_price))
        except InvalidOperation:
            return Response({
                "error": "Please, enter a valid price"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not new_price.is_finite():
            return Response({
                "error": "Please, enter a valid price"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if new_price < 0:
            return Response({
                "error": "Price can not be negative"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if new_price >= 10 ** 8:
            return Response({
                "error": "Price is too large"},
                status=status.HTTP_400_BAD_REQUEST
            )

        old_price = book.price
        book.price = new_price
        book.save(update_fields=["price"])
        book.refresh_from_db()
        return Response({
            "status": "success",
            "old_price": old_price,
            "new_price": book.price,
            "book": BookSerializer(book).data
        })

    @action(detail=False, methods=['get'])
    def statistics_by_category(self, request):
        """Кількість книг та середня ціна для кожної категорії (GET)"""
        stats = Category.objects.annotate(
            total_books=Count("books"),
            average_price=Avg("books__price"),
        ).values("id", "name", "total_books", "average_price").order_by("name")
        return Response({
            "status": "success",
            "data": list(stats)
        })


class LibraryStatsAPIView(APIView):
    def get(self, request):
        stats = Book.objects.aggregate(
            total_books=Count("id"),
            average_price=Avg("price"),
        )
        return Response({
            "status": "success",
            "data": stats
        })
