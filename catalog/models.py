from django.db import models
from django.db.models.functions import Upper, Trim

from core.models import TimeStampedModel


class Category(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Supplier(TimeStampedModel):
    name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    sku = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT, 
        related_name="products",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True, 
        blank=True,
        related_name="products",
    )
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    reorder_level = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.sku} - {self.name}"

    def save(self, *args, **kwargs):
        if self.sku:
            self.sku = self.sku.strip().upper()
        return super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="product_cost_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(selling_price__gte=0),
                name="product_price_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(selling_price__gte=models.F("unit_cost")),
                name="product_price_gte_cost",
            ),
            models.CheckConstraint(
                condition=models.Q(sku=Upper("sku")), 
                name="product_sku_uppercase",
            ),
            models.CheckConstraint(
                condition=~models.Q(sku=""),
                name="product_sku_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(sku=Trim("sku")),
                name="product_sku_trimmed",
            ),
        ]
