from rest_framework import viewsets

from accounts.permissions import IsAdminOrReadOnly
from core.mixins import ProtectedDeleteMixin

from .models import Warehouse
from .serializers import WarehouseSerializer


class WarehouseViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Warehouse.objects.order_by("name")
    serializer_class = WarehouseSerializer
    permission_classes = [IsAdminOrReadOnly]
    search_fields = ["name", "location"]
    ordering_fields = ["name"]
