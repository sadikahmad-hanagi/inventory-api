from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import UserViewSet, CurrentUserView

router = SimpleRouter()
router.register("users", UserViewSet)

urlpatterns = [
    path("auth/me/", CurrentUserView.as_view(), name="current-user"),
] + router.urls
