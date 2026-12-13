from django.db import models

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
                fields=["product", "warehouse"],
                name="unique_product_warehouse"
            )
        ]