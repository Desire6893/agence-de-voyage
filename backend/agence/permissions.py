from rest_framework.permissions import BasePermission

from .models import Role


def roles(*autorises):
    class PermissionRole(BasePermission):
        message = "Votre rôle ne permet pas de faire cette action."

        def has_permission(self, request, view):
            utilisateur = request.user
            return bool(utilisateur and utilisateur.is_authenticated and utilisateur.role in autorises)

    return PermissionRole


TousLesRoles = roles(Role.DIRECTRICE, Role.AGENT, Role.COMPTABLE)
PeutCreer = roles(Role.DIRECTRICE, Role.AGENT)
EstDirectrice = roles(Role.DIRECTRICE)
