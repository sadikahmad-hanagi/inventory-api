from django.db.models import F
from rest_framework import status, viewsets
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.response import Response

from drf_spectacular.utils import extend_schema

from accounts.permissions import (
    IsAdminRole,
    IsAdminOrReadOnly,
    IsAdminOrStaff,
)

from core.mixins import ProtectedDeleteMixin

from .models import Warehouse, StockLevel, StockMovement
from .serializers import (
    WarehouseSerializer,
    StockOperationSerializer,
    StockAdjustmentSerializer,
    StockTransferSerializer,
    StockLevelSerializer,
    StockMovementSerializer,
    LowStockSerializer,
)

from .services import (
    receive_stock,
    issue_stock,
    adjust_stock,
    transfer_stock,
)


class WarehouseViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Warehouse.objects.order_by("id")
    serializer_class = WarehouseSerializer
    permission_classes = [IsAdminOrReadOnly]
    search_fields = ["name", "location"]
    ordering_fields = ["name", "id"]


class ReceiveStockView(GenericAPIView):
    serializer_class = StockOperationSerializer
    permission_classes = [IsAdminOrStaff]

    @extend_schema(
        responses={
            201: StockMovementSerializer,
            400: None,
            401: None,
            403: None,
        }
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        movement = receive_stock(
            **serializer.validated_data,
            performed_by=request.user,
        )

        return Response(
            StockMovementSerializer(movement).data,
            status=status.HTTP_201_CREATED,
        )


class IssueStockView(GenericAPIView):
    serializer_class = StockOperationSerializer
    permission_classes = [IsAdminOrStaff]

    @extend_schema(
        responses={
            201: StockMovementSerializer,
            400: None,
            401: None,
            403: None,
            409: None,
        }
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        movement = issue_stock(
            **serializer.validated_data,
            performed_by=request.user,
        )

        return Response(
            StockMovementSerializer(movement).data,
            status=status.HTTP_201_CREATED,
        )


class AdjustStockView(GenericAPIView):
    serializer_class = StockAdjustmentSerializer
    permission_classes = [IsAdminRole]

    @extend_schema(
        responses={
            201: StockMovementSerializer,
            400: None,
            401: None,
            403: None,
        }
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        movement = adjust_stock(
            **serializer.validated_data,
            performed_by=request.user,
        )

        return Response(
            StockMovementSerializer(movement).data,
            status=status.HTTP_201_CREATED,
        )


class TransferStockView(GenericAPIView):
    queryset = StockMovement.objects.none()
    serializer_class = StockTransferSerializer
    permission_classes = [IsAdminOrStaff]

    @extend_schema(
        description="Returns two movements sharing a transfer UUID.",
        responses={
            201: StockMovementSerializer(many=True),
            400: None,
            401: None,
            403: None,
            409: None,
        },
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        outgoing, incoming = transfer_stock(
            **serializer.validated_data,
            performed_by=request.user,
        )

        return Response(
            StockMovementSerializer(
                [outgoing, incoming],
                many=True,
            ).data,
            status=status.HTTP_201_CREATED,
        )


class StockLevelViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = StockLevel.objects.select_related(
        "product",
        "warehouse",
    ).order_by("id")

    serializer_class = StockLevelSerializer
    permission_classes = [IsAdminOrStaff]
    filterset_fields = ["product", "warehouse"]


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = StockMovement.objects.select_related(
        "product",
        "warehouse",
        "performed_by",
    ).order_by("-created_at", "-id")

    serializer_class = StockMovementSerializer
    permission_classes = [IsAdminOrStaff]
    filterset_fields = [
        "product",
        "warehouse",
        "movement_type",
    ]


class LowStockReportView(ListAPIView):
    queryset = (
        StockLevel.objects.select_related(
            "product",
            "warehouse",
        )
        .filter(
            product__is_active=True,
            quantity__lte=F("product__reorder_level"),
        )
        .order_by("id")
    )

    serializer_class = LowStockSerializer
    permission_classes = [IsAdminOrStaff]
    filterset_fields = ["warehouse"]
