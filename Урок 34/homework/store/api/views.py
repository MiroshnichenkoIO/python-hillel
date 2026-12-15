from django.conf import settings
from django.db import transaction
from django.db.models import Count, Prefetch, QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from cart.models import CartItem, CartModel
from orders.models import Order
from orders.services import (
    add_items,
    cancel_order,
    check_lines,
    get_lines,
    pay_order,
)
from orders.tasks import send_order_email_task
from shop.models import Category, Product
from shop.services import OutOfStockError

from .filters import ProductFilter, OrderFilter
from .permissions import IsOwnerOrReadOnly
from .serializers import (
    ProductSerializer,
    CartItemSerializer,
    CartSerializer,
    CategoryDetailSerializer,
    CategorySerializer,
    OrderSerializer,
)


class CategoryViewSet(viewsets.ModelViewSet):
    """Категорії."""

    queryset = (
        Category.objects.annotate(products_count=Count("products"))
        .prefetch_related(Prefetch("products", Product.objects.online()))
        .order_by("name")
    )
    serializer_class = CategorySerializer
    lookup_field = "slug"

    def get_permissions(self) -> list:
        """Права."""
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminUser()]

    def get_serializer_class(self):
        """Серіалізатор."""
        if self.action == "retrieve":
            return CategoryDetailSerializer
        return CategorySerializer


@method_decorator(cache_page(settings.CACHE_TTL, cache="pages"), name="list")
class ProductViewSet(viewsets.ModelViewSet):
    """Товари."""

    queryset = (
        Product.objects.online().select_related("category").order_by("id")
    )
    serializer_class = ProductSerializer
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_class = ProductFilter
    search_fields = ["name", "brand", "sku", "barcodes__code"]
    ordering_fields = ["price", "name", "created_at"]

    def get_permissions(self) -> list:
        """Права."""
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAdminUser()]


class CartViewSet(viewsets.ViewSet):
    """Кошик."""

    permission_classes = [IsAuthenticated]
    serializer_class = CartSerializer

    def list(self, request: Request) -> Response:
        """Мій кошик."""
        cart, _ = CartModel.objects.get_or_create(user=request.user)
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["delete"])
    def clear(self, request: Request) -> Response:
        """Очистити."""
        CartItem.objects.filter(cart__user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartItemViewSet(viewsets.ModelViewSet):
    """Рядки кошика."""

    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self) -> QuerySet:
        """Лише свої."""
        if getattr(self, "swagger_fake_view", False):
            return CartItem.objects.none()
        return CartItem.objects.filter(
            cart__user=self.request.user
        ).prefetch_related(Prefetch("product", Product.objects.with_prices()))

    def perform_create(self, serializer) -> None:
        """Свій кошик."""
        cart, _ = CartModel.objects.get_or_create(user=self.request.user)
        serializer.save(cart=cart)


class OrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Замовлення."""

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]
    filter_backends = (DjangoFilterBackend, filters.OrderingFilter)
    filterset_class = OrderFilter
    ordering_fields = ["created_at"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self) -> QuerySet:
        """Свої або всі для адміна."""
        orders = Order.objects.prefetch_related(
            Prefetch("items__product", Product.objects.with_prices())
        ).order_by("-created_at")
        if getattr(self, "swagger_fake_view", False):
            return orders.none()
        if self.request.user.is_staff:
            return orders
        return orders.filter(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        """Замовлення з кошика."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = CartModel.objects.filter(user=request.user).first()
        lines = [
            {
                "product": item.product,
                "price": item.product.price,
                "quantity": item.quantity,
            }
            for item in (cart.get_items() if cart else [])
            if item.product.active and item.product.price is not None
        ]
        if not lines:
            return Response(
                {"error": "Cart is empty"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                order = serializer.save(user=request.user)
                add_items(order, lines)
                cart.items.all().delete()
        except OutOfStockError as error:
            return Response(
                {"error": f"Not enough stock: {error}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        send_order_email_task.delay(order.id)
        order = self.get_queryset().get(pk=order.pk)
        return Response(
            self.get_serializer(order).data, status=status.HTTP_201_CREATED
        )

    def update(self, request: Request, *args, **kwargs) -> Response:
        """Лише нове."""
        if self.get_object().status != Order.Status.NEW:
            return Response(
                {"error": "Only a new order can be changed"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            with transaction.atomic():
                response = super().update(request, *args, **kwargs)
                order = self.get_object()
                check_lines(order, get_lines(order))
        except OutOfStockError as error:
            return Response(
                {"error": f"Not enough stock: {error}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return response

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        """Скасувати."""
        order = self.get_object()
        if order.status != Order.Status.NEW:
            return Response(
                {"error": "Only a new order can be canceled"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        cancel_order(order)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminUser])
    def mark_paid(self, request: Request, pk: str | None = None) -> Response:
        """Оплачено."""
        order = self.get_object()
        if not order.paid:
            pay_order(order.pk)
        return Response(self.get_serializer(self.get_object()).data)
