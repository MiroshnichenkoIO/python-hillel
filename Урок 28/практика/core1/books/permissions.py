from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Читати можуть усі, змінювати — лише власник (або адмін)."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner == request.user or request.user.is_staff
