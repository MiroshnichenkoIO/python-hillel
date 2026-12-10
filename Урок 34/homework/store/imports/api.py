from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sales.services import get_sales

from .serializers import (
    BatchSerializer,
    ImportBatchDetailSerializer,
    ImportBatchSerializer,
    SalesExportSerializer,
    SalesQuerySerializer,
)
from .services import get_batches, receive_batch
from .tasks import process_source

EXPORT_LIMIT = 500


class CanImport(permissions.BasePermission):
    """Право імпорту."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Перевірка права."""
        return request.user.has_perm("imports.add_importbatch")


class ImportViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Імпорт JSON."""

    permission_classes = [CanImport]
    lookup_field = "batch_id"

    def get_queryset(self) -> QuerySet:
        """Пакети."""
        return get_batches()

    def get_serializer_class(self):
        """Серіалізатор."""
        if self.action == "retrieve":
            return ImportBatchDetailSerializer
        return ImportBatchSerializer

    @extend_schema(
        request=BatchSerializer,
        responses={200: ImportBatchSerializer, 202: ImportBatchSerializer},
    )
    def create(self, request: Request) -> Response:
        """Прийняти пакет."""
        serializer = BatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch, created = receive_batch(serializer.validated_data, request.user)
        if created:
            process_source.delay(batch.source)
        batch = self.get_queryset().get(pk=batch.pk)
        return Response(
            self.get_serializer(batch).data,
            status=status.HTTP_202_ACCEPTED if created else status.HTTP_200_OK,
        )


class SalesExportView(APIView):
    """Продажі для обліку."""

    permission_classes = [CanImport]

    @extend_schema(
        parameters=[SalesQuerySerializer], responses=SalesExportSerializer
    )
    def get(self, request: Request) -> Response:
        """Нові продажі."""
        query = SalesQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        after = query.validated_data["after"]
        sales = get_sales(query.validated_data["source"], after)
        sales = list(sales[:EXPORT_LIMIT])
        data = {"last_id": sales[-1].id if sales else after, "sales": sales}
        return Response(SalesExportSerializer(data).data)
