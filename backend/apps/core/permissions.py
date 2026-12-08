from rest_framework.permissions import BasePermission


class RolePermission(BasePermission):
    """Deny-by-default capability check.

    A view declares `required_cap = 'x.y'` or `action_caps = {'list': 'x.y', ...}`
    (keys: viewset action names or lowercase HTTP methods). 'authenticated' means any
    signed-in active user. Views with neither attribute are refused.
    """
    message = 'You do not have permission to perform this action.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        cap = getattr(view, 'required_cap', None)
        if cap is None:
            caps = getattr(view, 'action_caps', None) or {}
            cap = caps.get(getattr(view, 'action', None)) or caps.get(request.method.lower())
        if cap is None:
            return False
        return user.has_cap(cap)
