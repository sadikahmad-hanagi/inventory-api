from django.contrib import admin


from django.contrib import admin

from .models import StockLevel, StockMovement, Warehouse


class ReadOnlyModelAdmin(admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "location", "created_at")
    search_fields = ("name", "location")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("name",)


@admin.register(StockLevel)
class StockLevelAdmin(ReadOnlyModelAdmin):
    list_display = (
        "product",
        "warehouse",
        "quantity",
        "updated_at",
    )
    list_filter = ("warehouse",)
    search_fields = (
        "product__sku",
        "product__name",
        "warehouse__name",
    )
    list_select_related = ("product", "warehouse")
    ordering = ("product__sku", "warehouse__name")
    list_per_page = 50


@admin.register(StockMovement)
class StockMovementAdmin(ReadOnlyModelAdmin):
    list_display = (
        "id",
        "product",
        "warehouse",
        "movement_type",
        "quantity_change",
        "balance_after",
        "performed_by",
        "created_at",
    )
    list_filter = (
        "movement_type",
        "warehouse",
        "created_at",
    )
    search_fields = (
        "product__sku",
        "product__name",
        "warehouse__name",
        "performed_by__username",
        "reference",
        "=transfer_id",
    )
    list_select_related = (
        "product",
        "warehouse",
        "performed_by",
    )
    ordering = ("-created_at", "-id")
    date_hierarchy = "created_at"
    list_per_page = 50
