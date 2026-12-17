from decimal import Decimal

from rest_framework import serializers

from .models import Category, Product, Supplier


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = (
            "id",
            "name",
            "email",
            "phone",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class ProductSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(max_length=50)

    unit_cost = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )

    selling_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )

    class Meta:
        model = Product
        fields = (
            "id",
            "sku",
            "name",
            "category",
            "supplier",
            "unit_cost",
            "selling_price",
            "reorder_level",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_sku(self, value):
        value = value.strip().upper()

        if len(value) > 50:
            raise serializers.ValidationError(
                "SKU cannot exceed 50 characters after normalization."
            )

        products = Product.objects.filter(sku=value)

        if self.instance is not None:
            products = products.exclude(pk=self.instance.pk)

        if products.exists():
            raise serializers.ValidationError("A product with this SKU already exists.")

        return value

    def validate(self, attrs):
        unit_cost = attrs.get(
            "unit_cost",
            getattr(self.instance, "unit_cost", None),
        )

        selling_price = attrs.get(
            "selling_price",
            getattr(self.instance, "selling_price", None),
        )

        if selling_price < unit_cost:
            raise serializers.ValidationError(
                {"selling_price": "Selling price cannot be below unit cost."}
            )

        return attrs
