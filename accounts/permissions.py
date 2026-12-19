from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import User


class IsAdminRole(BasePermission):
    message = "Administrator access is required."

    def has_permission(self, request, view):
        user = request.user

        return (
            user.is_authenticated
            and user.is_active
            and user.role == User.RoleChoices.ADMIN
        )


class IsAdminOrReadOnly(BasePermission):
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        user = request.user

        if not user.is_authenticated or not user.is_active:
            return False

        if request.method in SAFE_METHODS:
            return user.role in (
                User.RoleChoices.ADMIN,
                User.RoleChoices.STAFF,
            )

        return user.role == User.RoleChoices.ADMIN


class IsAdminOrStaff(BasePermission):
    message = "Administrator or staff access is required."

    def has_permission(self, request, view):
        user = request.user

        return (
            user.is_authenticated
            and user.is_active
            and user.role
            in (
                User.RoleChoices.ADMIN,
                User.RoleChoices.STAFF,
            )
        )
