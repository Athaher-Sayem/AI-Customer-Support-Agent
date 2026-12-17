from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from freezegun import freeze_time
from rest_framework.test import APIClient

from apps.chat import widget_config as widget_config_module
from apps.chat.models import Conversation
from apps.chat.permissions import issue_session_token, origin_allowed
from apps.chat.throttling import (
    ChatMessageThrottle,
    WidgetIPThrottle,
    WidgetKeyThrottle,
    WidgetSessionThrottle,
)
from apps.chat.widget_config import cache_key
from apps.tenants.hours import is_open_now
from apps.tenants.models import Business, WidgetKey

pytestmark = pytest.mark.django_db


def make_key(business, allowed_domains=None, name="Default"):
    return WidgetKey.objects.create(
        business=business, name=name, allowed_domains=allowed_domains or []
    )


def config_get(client, key, **extra):
    return client.get("/api/v1/chat/widget-config/", HTTP_X_WIDGET_KEY=key.public_key, **extra)


def create_session(client, key, **extra):
    return client.post(
        "/api/v1/chat/sessions/",
        {},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        **extra,
    )


def send_message(client, key, session, text="Hello"):
    return client.post(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        {"text": text},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )


def test_widget_config_payload_defaults_and_cache(business, monkeypatch):
    key = WidgetKey.objects.get(business=business)
    calls = {"n": 0}
    original = widget_config_module.build_widget_config

    def counting(widget_key):
        calls["n"] += 1
        return original(widget_key)

    monkeypatch.setattr(widget_config_module, "build_widget_config", counting)
    cache.delete(cache_key(key.public_key))
    client = APIClient()
    first = config_get(client, key)
    assert first.status_code == 200
    body = first.json()
    assert body["business"]["name"] == business.name
    assert body["brand_color"] == "#0E6B57"
    assert body["greeting"]["en"] == "Hi! How can I help you today?"
    assert "আসসালামু আলাইকুম" in body["greeting"]["bn"]
    assert len(body["suggested_questions"]["en"]) == 3
    assert len(body["suggested_questions"]["bn"]) == 3
    assert body["poll_interval_seconds"] == 3
    assert body["is_open"] is True
    assert body["supported_languages"] == ["en", "bn"]
    assert body["launcher_position"] == "right" and body["launcher_shape"] == "circle"
    assert calls["n"] == 1
    second = config_get(client, key)
    assert second.status_code == 200
    assert calls["n"] == 1
    cache.delete(cache_key(key.public_key))
    config_get(client, key)
    assert calls["n"] == 2


def test_config_rejects_unknown_key_403(business):
    client = APIClient()
    response = client.get("/api/v1/chat/widget-config/", HTTP_X_WIDGET_KEY="wk_unknown")
    assert response.status_code == 403
    assert config_get(client, WidgetKey.objects.get(business=business)).status_code == 200


def test_origin_allowlist_exact_subdomain_and_lookalike_rejected(business):
    key = make_key(business, ["example.com"], "Allowlist")
    assert origin_allowed(key, "https://example.com", None) is True
    assert origin_allowed(key, "https://shop.example.com", None) is True
    assert origin_allowed(key, "https://shop.example.com:8443", None) is True
    assert origin_allowed(key, "https://evil-example.com", None) is False
    assert origin_allowed(key, None, None) is False
    assert origin_allowed(key, "null", None) is False
    assert origin_allowed(key, None, "https://shop.example.com/checkout") is True
    assert origin_allowed(key, None, "https://evil-example.com/x") is False


def test_empty_allowlist_allows_any_origin(business):
    key = make_key(business, [], "Open")
    assert origin_allowed(key, "https://anything.example", None) is True
    assert origin_allowed(key, None, None) is True


def test_disallowed_origin_gets_403_on_session_and_message_endpoints(
    business, fake_embeddings, fake_llm
):
    fake_llm([])
    key = make_key(business, ["example.com"], "Allowlist")
    client = APIClient()
    blocked = create_session(client, key, HTTP_ORIGIN="https://evil-example.com")
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "Origin not allowed"
    allowed = create_session(client, key, HTTP_ORIGIN="https://shop.example.com")
    assert allowed.status_code == 201
    session = allowed.json()
    blocked_message = send_message(client, key, session)
    # Missing Origin on a restricted key is rejected too.
    assert blocked_message.status_code == 403
    allowed_message = client.post(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        {"text": "Hello"},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
        HTTP_ORIGIN="https://shop.example.com",
    )
    assert allowed_message.status_code == 200


def test_is_open_now_weekday_bounds_overnight_and_dhaka_tz(business):
    business.business_hours = {"days": [0, 1, 2, 3, 4], "open": "09:00", "close": "18:00"}
    business.timezone = "Asia/Dhaka"
    # Monday 2026-01-05 10:00 Dhaka = 04:00 UTC
    with freeze_time("2026-01-05 04:00:00"):
        assert is_open_now(business) is True
    with freeze_time("2026-01-05 03:00:00"):  # 09:00 Dhaka exact open
        assert is_open_now(business) is True
    with freeze_time("2026-01-05 12:00:00"):  # 18:00 Dhaka exact close
        assert is_open_now(business) is False
    with freeze_time("2026-01-04 04:00:00"):  # Sunday Dhaka
        assert is_open_now(business) is False

    business.business_hours = {"days": [4], "open": "22:00", "close": "02:00"}  # Friday overnight
    with freeze_time("2026-01-09 17:00:00"):  # Friday 23:00 Dhaka
        assert is_open_now(business) is True
    with freeze_time("2026-01-09 19:30:00"):  # Saturday 01:30 Dhaka
        assert is_open_now(business) is True
    with freeze_time("2026-01-09 21:00:00"):  # Saturday 03:00 Dhaka
        assert is_open_now(business) is False
    with freeze_time("2026-01-08 17:00:00"):  # Thursday 23:00 Dhaka
        assert is_open_now(business) is False
    assert is_open_now(business, now=timezone.now()) in (True, False)


def test_empty_hours_always_open(business):
    business.business_hours = {}
    with freeze_time("2026-01-04 02:00:00"):
        assert is_open_now(business) is True


def test_throttle_returns_429_after_limit_and_scopes_per_key_and_session(
    business, monkeypatch, fake_embeddings, fake_llm
):
    fake_llm([])
    cache.clear()
    monkeypatch.setattr(WidgetSessionThrottle, "THROTTLE_RATES", {"widget_session": "100/min"})
    monkeypatch.setattr(WidgetKeyThrottle, "THROTTLE_RATES", {"widget_key": "2/min"})
    monkeypatch.setattr(WidgetIPThrottle, "THROTTLE_RATES", {"widget_ip": "100/min"})
    monkeypatch.setattr(ChatMessageThrottle, "THROTTLE_RATES", {"chat_message": "100/min"})
    key = make_key(business, [], "Throttle key")
    other_business = Business.objects.create(name="Other Throttle", slug="other-throttle")
    other_key = make_key(other_business, [], "Other key")
    client = APIClient()
    first = create_session(client, key)
    assert first.status_code == 201
    session = first.json()
    assert send_message(client, key, session).status_code == 200
    assert send_message(client, key, session).status_code == 429
    other_session = create_session(client, other_key)
    assert other_session.status_code == 201

    cache.clear()
    monkeypatch.setattr(WidgetKeyThrottle, "THROTTLE_RATES", {"widget_key": "100/min"})
    monkeypatch.setattr(ChatMessageThrottle, "THROTTLE_RATES", {"chat_message": "2/min"})
    session_a = create_session(client, key).json()
    assert send_message(client, key, session_a, "one").status_code == 200
    assert send_message(client, key, session_a, "two").status_code == 200
    assert send_message(client, key, session_a, "three").status_code == 429
    session_b = create_session(client, key).json()
    assert send_message(client, key, session_b, "fresh session").status_code == 200


def test_expired_session_token_403_and_reissue_extends(business, fake_embeddings, fake_llm):
    fake_llm([])
    key = make_key(business, [], "Expiry key")
    client = APIClient()
    session = create_session(client, key).json()
    conversation = Conversation.objects.get(public_id=session["id"])
    conversation.session_expires_at = timezone.now() - timedelta(minutes=1)
    conversation.save(update_fields=["session_expires_at"])
    expired = send_message(client, key, session)
    assert expired.status_code == 403
    poll = client.get(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )
    assert poll.status_code == 403

    conversation.refresh_from_db()
    new_token = issue_session_token(conversation)
    conversation.refresh_from_db()
    assert conversation.session_expires_at > timezone.now()
    assert new_token != session["session_token"]
    fresh = client.post(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        {"text": "Hello again"},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=new_token,
    )
    assert fresh.status_code == 200


def test_cors_headers_present_for_chat_path_only(business):
    key = WidgetKey.objects.get(business=business)
    client = APIClient()
    chat = config_get(client, key, HTTP_ORIGIN="https://landing.example")
    assert chat.status_code == 200
    assert chat["Access-Control-Allow-Origin"] == "*"
    preflight = client.options(
        "/api/v1/chat/sessions/",
        HTTP_ORIGIN="https://landing.example",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="x-widget-key,x-session-token,content-type",
    )
    assert preflight["Access-Control-Allow-Origin"] == "*"
    assert "x-widget-key" in preflight.get("Access-Control-Allow-Headers", "").lower()
    leads = client.options(
        "/api/v1/public/leads/",
        HTTP_ORIGIN="https://landing.example",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
    )
    assert leads["Access-Control-Allow-Origin"] == "*"
    health = client.get("/api/health/", HTTP_ORIGIN="https://landing.example")
    assert health.status_code == 200
    assert "Access-Control-Allow-Origin" not in health
