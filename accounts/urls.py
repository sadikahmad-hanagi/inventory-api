from django.urls import path
from rest_framework.routers import SimpleRouter
from rest_framework.throttling import AnonRateThrottle

from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenBlacklistView,
)

from .views import (
    UserViewSet,
    CurrentUserView,
    ChangePasswordView,
)

router = SimpleRouter()
router.register("users", UserViewSet)

urlpatterns = [
    path(
        "auth/token/",
        TokenObtainPairView.as_view(throttle_classes=[AnonRateThrottle]),
        name="token_obtain_pair",
    ),
    path(
        "auth/token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh",
    ),
    path(
        "auth/logout/",
        TokenBlacklistView.as_view(),
        name="token_blacklist",
    ),
    path(
        "auth/me/",
        CurrentUserView.as_view(),
        name="current-user",
    ),
    path(
        "auth/change-password/",
        ChangePasswordView.as_view(),
        name="change-password",
    ),
] + router.urls
