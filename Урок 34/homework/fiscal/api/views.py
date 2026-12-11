from collections.abc import Callable

from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from receipts.models import CashRegister
from receipts.providers.base import ProviderRejected, ProviderUnavailable
from receipts.services import (
    ShiftError,
    close_shift,
    create_receipt,
    move_cash,
    open_shift,
)
from receipts.tasks import register_one

from .serializers import (
    CashOperationSerializer,
    ReceiptCreateSerializer,
    ReceiptSerializer,
    RegisterSerializer,
    ShiftOpenSerializer,
    ShiftSerializer,
)


class ServiceUnavailable(APIException):
    """ПРРО не відповідає."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


class IsStore(permissions.BasePermission):
    """Магазин."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Перевірка права."""
        return request.user.has_perm("receipts.add_receipt")


class ReceiptCreateView(generics.GenericAPIView):
    """Чеки."""

    serializer_class = ReceiptCreateSerializer
    permission_classes = [IsStore]

    @extend_schema(responses=ReceiptSerializer)
    def post(self, request: Request) -> Response:
        """Прийняти або показати."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt, created = create_receipt(**serializer.validated_data)
        if created:
            register_one.delay(receipt.pk)
        return Response(ReceiptSerializer(receipt).data)


class RegisterViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Каси і зміни."""

    queryset = CashRegister.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [IsStore]
    lookup_field = "code"

    def change_shift(self, service: Callable, *args) -> Response:
        """Відкрити чи закрити."""
        try:
            shift = service(self.get_object().code, *args)
        except ProviderUnavailable as error:
            raise ServiceUnavailable(str(error)) from error
        except (ShiftError, ProviderRejected) as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(ShiftSerializer(shift).data)

    @extend_schema(request=ShiftOpenSerializer, responses=ShiftSerializer)
    @action(detail=True, methods=["post"])
    def open(self, request: Request, code: str) -> Response:
        """Відкрити зміну."""
        serializer = ShiftOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self.change_shift(
            open_shift, serializer.validated_data["cashier"]
        )

    @extend_schema(request=None, responses=ShiftSerializer)
    @action(detail=True, methods=["post"])
    def close(self, request: Request, code: str) -> Response:
        """Закрити зміну."""
        return self.change_shift(close_shift)

    @extend_schema(request=CashOperationSerializer, responses=ShiftSerializer)
    @action(detail=True, methods=["post"])
    def cash(self, request: Request, code: str) -> Response:
        """Внести або вилучити готівку."""
        serializer = CashOperationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self.change_shift(move_cash, serializer.validated_data)
