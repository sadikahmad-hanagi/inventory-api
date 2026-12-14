from django.contrib import admin


from django.contrib import admin

from .models import Category, Product, Supplier


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_at", "updated_at")
    search_fields = ("name",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("name",)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "email", "phone")
    search_fields = ("name", "email", "phone")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "sku",
        "name",
        "category",
        "supplier",
        "unit_cost",
        "selling_price",
        "reorder_level",
        "is_active",
    )
    list_filter = ("is_active", "category", "supplier")
    search_fields = ("sku", "name")
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("category", "supplier")
    list_select_related = ("category", "supplier")
    ordering = ("sku",)
    list_per_page = 50
