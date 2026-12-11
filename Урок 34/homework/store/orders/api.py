from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from sales.api import CanSell, save_sale
from sales.serializers import (
    OrderPaySerializer,
    SaleSerializer,
    WarehouseQuerySerializer,
)
from sales.services import SaleError

from .models import Order
from .serializers import PickupOrderSerializer
from .services import issue_order, pay_at_pos


class PickupOrderViewSet(viewsets.GenericViewSet):
    """Самовивіз на касі."""

    queryset = Order.objects.filter(pickup__isnull=False).prefetch_related(
        "items__product"
    )
    serializer_class = PickupOrderSerializer
    permission_classes = [CanSell]
    throttle_classes = []
    pagination_class = None
    filter_backends = []

    def get_waiting(self, request: Request) -> QuerySet[Order]:
        """Ще не видані."""
        query = WarehouseQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        return self.get_queryset().filter(
            pickup=query.validated_data["warehouse"],
            status__in=(Order.Status.NEW, Order.Status.PAID),
        )

    @extend_schema(
        parameters=[WarehouseQuerySerializer],
        responses=PickupOrderSerializer(many=True),
    )
    def list(self, request: Request) -> Response:
        """Замовлення магазину."""
        orders = self.get_waiting(request)
        return Response(self.get_serializer(orders, many=True).data)

    @extend_schema(request=OrderPaySerializer, responses=SaleSerializer)
    @action(detail=True, methods=["post"])
    def pay(self, request: Request, pk: str | None = None) -> Response:
        """Оплатити і видати."""
        serializer = OrderPaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return save_sale(
            pay_at_pos,
            self.get_object(),
            serializer.validated_data,
            request.user,
        )

    @extend_schema(request=None, responses=PickupOrderSerializer)
    @action(detail=True, methods=["post"])
    def issue(self, request: Request, pk: str | None = None) -> Response:
        """Видати оплачене."""
        try:
            order = issue_order(self.get_object())
        except SaleError as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(self.get_serializer(order).data)
