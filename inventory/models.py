from django.db import models
from django.conf import settings

from core.models import TimeStampedModel
from catalog.models import Product


class Warehouse(TimeStampedModel):
    name = models.CharField(max_length=150, unique=True)
    location = models.CharField(max_length=255)

    def __str__(self):
        return self.name


class StockLevel(TimeStampedModel):
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="stock_levels",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="stock_levels",
    )
    quantity = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.product.sku} | {self.warehouse.name} | {self.quantity}"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "warehouse"], name="unique_product_warehouse"
            )
        ]


class StockMovement(models.Model):

    class MovementType(models.TextChoices):
        RECEIPT = "RECEIPT", "Receipt"
        ISSUE = "ISSUE", "Issue"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        TRANSFER_IN = "TRANSFER_IN", "Transfer In"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"

    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="stock_movements"
    )
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name="stock_movements"
    )
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity_change = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    reference = models.CharField(max_length=100, blank=True)
    note = models.TextField(blank=True)
    transfer_id = models.UUIDField(null=True, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
            return f"{self.movement_type}: {self.product} ({self.quantity_change:+d}) @ {self.warehouse}"

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    movement_type__in=[
                        "RECEIPT",
                        "ISSUE",
                        "ADJUSTMENT",
                        "TRANSFER_IN",
                        "TRANSFER_OUT",
                    ]
                ),
                name="movement_type_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(quantity_change=0),
                name="movement_quantity_non_zero",
            ),
            models.CheckConstraint(
                condition=~models.Q(movement_type__in=["RECEIPT", "TRANSFER_IN"])
                | models.Q(quantity_change__gt=0),
                name="movement_incoming_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(movement_type__in=["ISSUE", "TRANSFER_OUT"])
                | models.Q(quantity_change__lt=0),
                name="movement_outgoing_negative",
            ),
            models.CheckConstraint(
                condition=~models.Q(movement_type__in=["TRANSFER_IN", "TRANSFER_OUT"])
                | models.Q(transfer_id__isnull=False),
                name="movement_transfer_id_required",
            ),
            models.CheckConstraint(
                condition=models.Q(movement_type__in=["TRANSFER_IN", "TRANSFER_OUT"])
                | models.Q(transfer_id__isnull=True),
                name="movement_non_transfer_id_null",
            ),
        ]