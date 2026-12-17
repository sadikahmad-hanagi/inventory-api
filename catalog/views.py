from rest_framework import mixins, viewsets

from accounts.permissions import IsAdminOrReadOnly
from core.mixins import ProtectedDeleteMixin

from catalog.models import Category, Supplier, Product
from catalog.serializers import (
    CategorySerializer,
    ProductSerializer,
    SupplierSerializer
)


class CategoryViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Category.objects.order_by("name")
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    search_fields = ["name"]
    ordering_fields = ["name"]


class SupplierViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Supplier.objects.order_by("name", "id")
    serializer_class = SupplierSerializer
    permission_classes = [IsAdminOrReadOnly]
    search_fields = ["name"]
    ordering_fileds = ["name"]


class ProductViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet
):
    queryset = Product.objects.select_related("category", "supplier").order_by("sku")

    serializer_class = ProductSerializer
    permission_classes = [IsAdminOrReadOnly]

    search_fields = ["sku", "name"]
    filterset_fields = ["category", "supplier", "is_active"]
    ordering_fields = ["sku", "name", "selling_price", "unit_cost"]
