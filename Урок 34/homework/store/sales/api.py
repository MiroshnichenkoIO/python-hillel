from collections.abc import Callable

from django.db.models import Q, QuerySet
from django.utils.translation import gettext as _
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import (
    APIException,
    ValidationError,
)
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from clients import fiscal
from shop.models import Product, Warehouse
from shop.services import OutOfStockError

from .models import Sale
from .serializers import (
    CashOperationSerializer,
    CashierSerializer,
    PosProductSerializer,
    ProductQuerySerializer,
    RefundCreateSerializer,
    RegisterSerializer,
    SaleCreateSerializer,
    SaleSerializer,
    ShiftSerializer,
    SummarySerializer,
    WarehouseQuerySerializer,
)
from .services import (
    SaleError,
    close_shift,
    get_summary,
    get_today_sales,
    refund_sale,
    sell_at_pos,
)

PRODUCTS_LIMIT = 30


class CanSell(permissions.BasePermission):
    """Право продажу."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Перевірка права."""
        return request.user.has_perm("sales.add_sale")


class CanRefund(permissions.BasePermission):
    """Право повернення."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Перевірка права."""
        return request.user.has_perm("sales.refund_sale")


class FiscalServiceDown(APIException):
    """Сервіс чеків не відповідає."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


class CashierView(APIView):
    """Хто за касою."""

    permission_classes = [CanSell]
    throttle_classes = []

    @extend_schema(responses=CashierSerializer)
    def get(self, request: Request) -> Response:
        """Касир і магазини."""
        data = {
            "username": request.user.username,
            "can_refund": request.user.has_perm("sales.refund_sale"),
            "warehouses": Warehouse.objects.order_by("name"),
        }
        return Response(CashierSerializer(data).data)


class PosProductView(APIView):
    """Товари для каси."""

    permission_classes = [CanSell]
    throttle_classes = []

    @extend_schema(
        parameters=[ProductQuerySerializer],
        responses=PosProductSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        """Пошук."""
        query = ProductQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        products = Product.objects.for_warehouse(data["warehouse"])
        if data.get("barcode"):
            products = products.filter(barcodes__code=data["barcode"])
        elif data.get("search"):
            search = data["search"]
            products = products.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(sku__icontains=search)
            )
        products = products.prefetch_related("barcodes").order_by("name")
        if not data["all"]:
            products = products[:PRODUCTS_LIMIT]
        return Response(PosProductSerializer(products, many=True).data)


def save_sale(service: Callable, *args) -> Response:
    """Провести документ."""
    try:
        sale, created = service(*args)
    except OutOfStockError as error:
        message = _("Недостатньо на складі: %(name)s") % {"name": error}
        raise ValidationError({"detail": message}) from error
    except SaleError as error:
        raise ValidationError({"detail": str(error)}) from error
    return Response(
        SaleSerializer(sale).data,
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


class SaleViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Продажі каси."""

    serializer_class = SaleSerializer
    permission_classes = [CanSell]
    throttle_classes = []
    pagination_class = None
    filter_backends = []

    def get_queryset(self) -> QuerySet[Sale]:
        """Свої або всі."""
        if getattr(self, "swagger_fake_view", False):
            return Sale.objects.none()
        sales = Sale.objects.all()
        if self.action in ("list", "summary"):
            sales = get_today_sales()
        if not self.request.user.has_perm("sales.refund_sale"):
            sales = sales.filter(cashier=self.request.user)
        return (
            sales.filter(channel=Sale.Channel.POS)
            .select_related("warehouse", "cashier")
            .prefetch_related("lines__product", "lines__refunds", "payments")
        )

    @extend_schema(request=SaleCreateSerializer, responses=SaleSerializer)
    def create(self, request: Request) -> Response:
        """Продати."""
        serializer = SaleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return save_sale(sell_at_pos, serializer.validated_data, request.user)

    @extend_schema(request=RefundCreateSerializer, responses=SaleSerializer)
    @action(
        detail=True, methods=["post"], permission_classes=[CanSell, CanRefund]
    )
    def refund(self, request: Request, pk: str | None = None) -> Response:
        """Повернути."""
        sale = self.get_object()
        serializer = RefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return save_sale(
            refund_sale, sale, serializer.validated_data, request.user
        )

    @extend_schema(responses=SummarySerializer)
    @action(detail=False)
    def summary(self, request: Request) -> Response:
        """Виручка за сьогодні."""
        totals = get_summary(self.get_queryset())
        return Response(SummarySerializer(totals).data)


class ShiftViewSet(viewsets.ViewSet):
    """Зміна каси."""

    permission_classes = [CanSell]
    throttle_classes = []

    def get_warehouse(self, data: dict) -> Warehouse:
        """Обраний магазин."""
        serializer = WarehouseQuerySerializer(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data["warehouse"]

    def ask(self, service: Callable, *args) -> Response:
        """Запитати сервіс чеків."""
        try:
            return Response(service(*args))
        except fiscal.FiscalUnavailable as error:
            raise FiscalServiceDown(str(error)) from error
        except (fiscal.FiscalError, SaleError) as error:
            raise ValidationError({"detail": str(error)}) from error

    @extend_schema(
        parameters=[WarehouseQuerySerializer], responses=RegisterSerializer
    )
    def list(self, request: Request) -> Response:
        """Чи відкрита зміна."""
        warehouse = self.get_warehouse(request.query_params)
        return self.ask(fiscal.get_register, warehouse.code)

    @extend_schema(request=WarehouseQuerySerializer, responses=ShiftSerializer)
    @action(detail=False, methods=["post"])
    def open(self, request: Request) -> Response:
        """Відкрити зміну."""
        warehouse = self.get_warehouse(request.data)
        return self.ask(
            fiscal.open_shift, warehouse.code, request.user.username
        )

    @extend_schema(request=WarehouseQuerySerializer, responses=ShiftSerializer)
    @action(detail=False, methods=["post"])
    def close(self, request: Request) -> Response:
        """Закрити зміну."""
        warehouse = self.get_warehouse(request.data)
        return self.ask(close_shift, warehouse, request.user)

    @extend_schema(request=CashOperationSerializer, responses=ShiftSerializer)
    @action(detail=False, methods=["post"])
    def cash(self, request: Request) -> Response:
        """Внести або вилучити готівку."""
        serializer = CashOperationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        operation = serializer.validated_data
        data = {
            "key": str(operation["key"]),
            "kind": operation["kind"],
            "amount": str(operation["amount"]),
            "comment": operation["comment"],
            "cashier": request.user.username,
        }
        return self.ask(fiscal.move_cash, operation["warehouse"].code, data)
