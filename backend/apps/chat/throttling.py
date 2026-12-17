import hashlib

from rest_framework.throttling import SimpleRateThrottle


class WidgetIPThrottle(SimpleRateThrottle):
    scope = "widget_ip"

    def get_cache_key(self, request, view):
        ip = request.META.get("REMOTE_ADDR") or "unknown"
        return self.cache_format % {"scope": self.scope, "ident": ip}


class WidgetSessionThrottle(SimpleRateThrottle):
    scope = "widget_session"

    def get_cache_key(self, request, view):
        ip = request.META.get("REMOTE_ADDR") or "unknown"
        return self.cache_format % {"scope": self.scope, "ident": ip}


class WidgetKeyThrottle(SimpleRateThrottle):
    scope = "widget_key"

    def get_cache_key(self, request, view):
        key = request.headers.get("X-Widget-Key") or "anon"
        return self.cache_format % {"scope": self.scope, "ident": key}


def _session_ident(request) -> str:
    key = request.headers.get("X-Widget-Key") or "anon"
    token = request.headers.get("X-Session-Token") or ""
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16] if token else "anon"
    return f"{key}:{digest}"


class ChatMessageThrottle(SimpleRateThrottle):
    scope = "chat_message"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": _session_ident(request)}


class FeedbackThrottle(SimpleRateThrottle):
    scope = "feedback"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": _session_ident(request)}


class CsatThrottle(SimpleRateThrottle):
    scope = "csat"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": _session_ident(request)}


class LeadsIPThrottle(SimpleRateThrottle):
    scope = "leads"

    def get_cache_key(self, request, view):
        ip = request.META.get("REMOTE_ADDR") or "unknown"
        return self.cache_format % {"scope": self.scope, "ident": ip}
