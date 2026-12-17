import hashlib
import hmac
import secrets
from datetime import timedelta
from urllib.parse import urlparse

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def issue_session_token(conversation) -> str:
    raw = secrets.token_urlsafe(32)
    conversation.session_token_hash = _hash_token(raw)
    conversation.session_expires_at = timezone.now() + timedelta(hours=24)
    conversation.save(update_fields=["session_token_hash", "session_expires_at", "updated_at"])
    return raw


def check_session_token(conversation, raw: str) -> bool:
    if not raw or not conversation.session_token_hash:
        return False
    expires_at = conversation.session_expires_at
    if expires_at is not None and timezone.now() >= expires_at:
        return False
    return hmac.compare_digest(conversation.session_token_hash, _hash_token(raw))


def _origin_host(value: str | None) -> str:
    if not value:
        return ""
    cleaned = value.strip()
    if not cleaned or cleaned.lower() == "null":
        return ""
    parsed = urlparse(cleaned if "://" in cleaned else f"//{cleaned}")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    return host


def origin_allowed(widget_key, origin: str | None, referer: str | None) -> bool:
    allowed = [str(d).strip().lower() for d in (widget_key.allowed_domains or []) if str(d).strip()]
    if not allowed:
        return True
    host = _origin_host(origin) or _origin_host(referer)
    if not host:
        return False
    for domain in allowed:
        clean = domain.removeprefix("*.").rstrip(".")
        if not clean:
            continue
        if host == clean or host.endswith("." + clean):
            return True
    return False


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
        if not origin_allowed(
            widget_key,
            request.headers.get("Origin"),
            request.headers.get("Referer"),
        ):
            raise PermissionDenied("Origin not allowed")
        request.widget_key = widget_key
        request.business = widget_key.business
        return True
