from rest_framework.routers import SimpleRouter

from inventory.views import (
    WarehouseViewSet,
)

router = SimpleRouter()

router.register("warehouses", WarehouseViewSet)

urlpatterns = router.urls
