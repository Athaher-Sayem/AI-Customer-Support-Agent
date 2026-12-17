from rest_framework.permissions import BasePermission


def get_business_from_request(request):
    raw = request.headers.get("X-Business-ID")
    if not raw:
        return None
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return None
    try:
        business_id = int(raw)
    except (TypeError, ValueError):
        return None
    from apps.tenants.models import BusinessMember

    membership = (
        BusinessMember.objects.select_related("business")
        .filter(business_id=business_id, user=user)
        .first()
    )
    if membership is None:
        return None
    request.business = membership.business
    request.business_role = membership.role
    return membership.business


class IsBusinessMember(BasePermission):
    def has_permission(self, request, view):
        return get_business_from_request(request) is not None


class IsBusinessOwner(IsBusinessMember):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return getattr(request, "business_role", None) == "owner"
