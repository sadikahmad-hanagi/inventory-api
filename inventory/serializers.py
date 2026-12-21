from rest_framework import serializers

from catalog.models import Product

from .models import Warehouse, StockLevel, StockMovement
from .services import MAX_QUANTITY


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = (
            "id",
            "name",
            "location",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class StockOperationSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    quantity = serializers.IntegerField(
        min_value=1,
        max_value=MAX_QUANTITY,
    )
    reference = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    note = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )


class StockAdjustmentSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    counted_quantity = serializers.IntegerField(
        min_value=0,
        max_value=MAX_QUANTITY,
    )
    reference = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    note = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )


class StockTransferSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    source_warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.all()
    )
    destination_warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.all()
    )
    quantity = serializers.IntegerField(
        min_value=1,
        max_value=MAX_QUANTITY,
    )
    reference = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    note = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )


class StockLevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockLevel
        fields = (
            "id",
            "product",
            "warehouse",
            "quantity",
            "updated_at",
        )
        read_only_fields = fields


class StockMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockMovement
        fields = (
            "id",
            "product",
            "warehouse",
            "movement_type",
            "quantity_change",
            "balance_after",
            "performed_by",
            "reference",
            "note",
            "transfer_id",
            "created_at",
        )
        read_only_fields = fields


class LowStockSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source="product.name",
        read_only=True,
    )
    sku = serializers.CharField(
        source="product.sku",
        read_only=True,
    )
    warehouse_name = serializers.CharField(
        source="warehouse.name",
        read_only=True,
    )
    reorder_level = serializers.IntegerField(
        source="product.reorder_level",
        read_only=True,
    )

    class Meta:
        model = StockLevel
        fields = (
            "product",
            "product_name",
            "sku",
            "warehouse",
            "warehouse_name",
            "quantity",
            "reorder_level",
        )
        read_only_fields = fields
