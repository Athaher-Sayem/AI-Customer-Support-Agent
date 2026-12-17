import hashlib
import hmac
import secrets

from rest_framework.permissions import BasePermission


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def issue_session_token(conversation) -> str:
    raw = secrets.token_urlsafe(32)
    conversation.session_token_hash = _hash_token(raw)
    conversation.save(update_fields=["session_token_hash", "updated_at"])
    return raw


def check_session_token(conversation, raw: str) -> bool:
    if not raw or not conversation.session_token_hash:
        return False
    return hmac.compare_digest(conversation.session_token_hash, _hash_token(raw))


class HasWidgetKey(BasePermission):
    def has_permission(self, request, view):
        raw = request.headers.get("X-Widget-Key")
        if not raw:
            return False
        from apps.tenants.models import WidgetKey

        widget_key = (
            WidgetKey.objects.select_related("business")
            .filter(public_key=raw, is_active=True)
            .first()
        )
        if widget_key is None:
            return False
        request.widget_key = widget_key
        request.business = widget_key.business
        return True
