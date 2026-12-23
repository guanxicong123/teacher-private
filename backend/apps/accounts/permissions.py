from rest_framework import permissions
from rest_framework.authentication import (
    SessionAuthentication as BaseSessionAuthentication,
)

from .models import User


class SessionAuthentication(BaseSessionAuthentication):
    def authenticate_header(self, request):
        return "Session"


class AuthenticatedRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user.is_authenticated and request.user.role in User.Role.values
        )


class AdminWrite(AuthenticatedRole):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and (
            request.method in permissions.SAFE_METHODS
            or request.user.role == User.Role.SUPER_ADMIN
        )


class AdminOnly(AuthenticatedRole):
    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.user.role == User.Role.SUPER_ADMIN
        )
