from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    WarehouseViewSet,
    ReceiveStockView,
    IssueStockView,
    AdjustStockView,
    TransferStockView,
    StockLevelViewSet,
    StockMovementViewSet,
    LowStockReportView,
)

router = SimpleRouter()

router.register("warehouses", WarehouseViewSet)
router.register("stock-levels", StockLevelViewSet)
router.register("movements", StockMovementViewSet)


urlpatterns = [
    path(
        "stock/receive/",
        ReceiveStockView.as_view(),
        name="stock-receive",
    ),
    path(
        "stock/issue/",
        IssueStockView.as_view(),
        name="stock-issue",
    ),
    path(
        "stock/adjust/",
        AdjustStockView.as_view(),
        name="stock-adjust",
    ),
    path(
        "stock/transfer/",
        TransferStockView.as_view(),
        name="stock-transfer",
    ),
    path(
        "reports/low-stock/",
        LowStockReportView.as_view(),
        name="low-stock-report",
    ),
] + router.urls
