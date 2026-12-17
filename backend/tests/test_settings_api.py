import io

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.chat.widget_config import cache_key
from apps.tenants.models import Business, WidgetKey

pytestmark = pytest.mark.django_db


def png_bytes(size=(4, 4), color=(14, 107, 87)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def public_config(business, origin=None):
    key = WidgetKey.objects.get(business=business, is_active=True)
    headers = {"HTTP_X_WIDGET_KEY": key.public_key}
    if origin:
        headers["HTTP_ORIGIN"] = origin
    return APIClient().get("/api/v1/chat/widget-config/", **headers), key


def test_widget_settings_patch_updates_and_invalidates_config_cache(business, owner_client):
    public, key = public_config(business)
    assert public.status_code == 200 and public.json()["brand_color"] == "#0E6B57"
    assert cache.get(cache_key(key.public_key)) is not None
    patched = owner_client.patch(
        "/api/v1/dashboard/settings/widget/",
        {"brand_color": "#0B5CAD", "widget_greeting_en": "Hello from cache test"},
        format="json",
    )
    assert patched.status_code == 200, patched.content
    body = patched.json()
    assert body["brand_color"] == "#0B5CAD"
    assert body["widget_greeting_en"] == "Hello from cache test"
    refreshed, _ = public_config(business)
    assert refreshed.json()["brand_color"] == "#0B5CAD"
    assert refreshed.json()["greeting"]["en"] == "Hello from cache test"


def test_mid_contrast_gray_rejected_and_brand_green_accepted(business, owner_client):
    rejected = owner_client.patch(
        "/api/v1/dashboard/settings/widget/", {"brand_color": "#808080"}, format="json"
    )
    assert rejected.status_code == 400
    assert rejected.json()["brand_color"] == [
        "Choose a lighter or darker color so text stays readable."
    ]
    accepted = owner_client.patch(
        "/api/v1/dashboard/settings/widget/", {"brand_color": "#0E6B57"}, format="json"
    )
    assert accepted.status_code == 200
    invalid_hex = owner_client.patch(
        "/api/v1/dashboard/settings/widget/", {"brand_color": "green"}, format="json"
    )
    assert invalid_hex.status_code == 400


def test_quick_replies_must_be_string_lists_max_6_each(business, owner_client):
    ok = owner_client.patch(
        "/api/v1/dashboard/settings/widget/",
        {"quick_replies": {"en": ["Track order", "Returns"]}},
        format="json",
    )
    assert ok.status_code == 200
    assert ok.json()["quick_replies"]["en"] == ["Track order", "Returns"]
    too_many = owner_client.patch(
        "/api/v1/dashboard/settings/widget/",
        {"quick_replies": {"en": [f"Q{i}" for i in range(7)]}},
        format="json",
    )
    assert too_many.status_code == 400
    not_strings = owner_client.patch(
        "/api/v1/dashboard/settings/widget/",
        {"quick_replies": {"en": [1, 2]}},
        format="json",
    )
    assert not_strings.status_code == 400
    bad_lang = owner_client.patch(
        "/api/v1/dashboard/settings/widget/",
        {"quick_replies": {"fr": ["Bonjour"]}},
        format="json",
    )
    assert bad_lang.status_code == 400
    merged = owner_client.patch(
        "/api/v1/dashboard/settings/widget/",
        {"quick_replies": {"bn": ["অর্ডার কোথায়?"]}},
        format="json",
    )
    assert merged.json()["quick_replies"]["en"] == ["Track order", "Returns"]
    assert merged.json()["quick_replies"]["bn"] == ["অর্ডার কোথায়?"]


def test_logo_upload_validates_type_and_size_and_updates_business(business, owner_client):
    good = SimpleUploadedFile("logo.png", png_bytes(), content_type="image/png")
    uploaded = owner_client.post(
        "/api/v1/dashboard/settings/logo/", {"logo": good}, format="multipart"
    )
    assert uploaded.status_code == 201, uploaded.content
    url = uploaded.json()["logo_url"]
    assert "/media/logos/" in url and url.endswith(".png")
    business.refresh_from_db()
    assert business.logo_url == url

    wrong_type = SimpleUploadedFile("logo.txt", b"hello", content_type="text/plain")
    assert (
        owner_client.post(
            "/api/v1/dashboard/settings/logo/", {"logo": wrong_type}, format="multipart"
        ).status_code
        == 400
    )
    fake_image = SimpleUploadedFile("logo.png", b"not an image", content_type="image/png")
    assert (
        owner_client.post(
            "/api/v1/dashboard/settings/logo/", {"logo": fake_image}, format="multipart"
        ).status_code
        == 400
    )
    too_big = SimpleUploadedFile("big.png", b"x" * (512 * 1024 + 10), content_type="image/png")
    assert (
        owner_client.post(
            "/api/v1/dashboard/settings/logo/", {"logo": too_big}, format="multipart"
        ).status_code
        == 400
    )


def test_business_hours_validation_and_default_language_in_supported(business, owner_client):
    valid = owner_client.patch(
        "/api/v1/dashboard/settings/business/",
        {
            "business_hours": {"days": [1, 2, 3, 4, 5], "open": "09:00", "close": "18:00"},
            "name": "Demo Shop Ltd",
            "escalation_email": "care@example.com",
        },
        format="json",
    )
    assert valid.status_code == 200
    assert valid.json()["business_hours"]["days"] == [1, 2, 3, 4, 5]
    assert valid.json()["name"] == "Demo Shop Ltd"
    for bad_hours in [
        {"days": [7], "open": "09:00", "close": "18:00"},
        {"days": [1, 1], "open": "09:00", "close": "18:00"},
        {"days": [], "open": "09:00", "close": "18:00"},
        {"days": [1], "open": "9:00", "close": "18:00"},
        {"days": [1], "open": "09:00", "close": "25:00"},
    ]:
        response = owner_client.patch(
            "/api/v1/dashboard/settings/business/",
            {"business_hours": bad_hours},
            format="json",
        )
        assert response.status_code == 400, bad_hours
    cleared = owner_client.patch(
        "/api/v1/dashboard/settings/business/", {"business_hours": {}}, format="json"
    )
    assert cleared.status_code == 200 and cleared.json()["business_hours"] == {}
    mismatch = owner_client.patch(
        "/api/v1/dashboard/settings/business/",
        {"supported_languages": ["en"], "default_language": "bn"},
        format="json",
    )
    assert mismatch.status_code == 400 and "default_language" in mismatch.json()
    allowed = owner_client.patch(
        "/api/v1/dashboard/settings/business/",
        {"supported_languages": ["en", "bn"], "default_language": "bn"},
        format="json",
    )
    assert allowed.status_code == 200 and allowed.json()["default_language"] == "bn"
    empty_langs = owner_client.patch(
        "/api/v1/dashboard/settings/business/", {"supported_languages": []}, format="json"
    )
    assert empty_langs.status_code == 400


def test_allowed_domains_validation_persists_and_affects_origin_check(business, owner_client):
    key = WidgetKey.objects.get(business=business)
    assert public_config(business, origin="https://evil.example")[0].status_code == 200
    patched = owner_client.patch(
        f"/api/v1/dashboard/settings/widget-keys/{key.id}/",
        {"allowed_domains": ["Example.COM", "shop.example.com"]},
        format="json",
    )
    assert patched.status_code == 200, patched.content
    assert patched.json()["allowed_domains"] == ["example.com", "shop.example.com"]
    key.refresh_from_db()
    assert key.allowed_domains == ["example.com", "shop.example.com"]
    assert public_config(business, origin="https://shop.example.com")[0].status_code == 200
    assert public_config(business, origin="https://evil.example")[0].status_code == 403
    bad = owner_client.patch(
        f"/api/v1/dashboard/settings/widget-keys/{key.id}/",
        {"allowed_domains": ["https://not-a-domain"]},
        format="json",
    )
    assert bad.status_code == 400


def test_rotate_key_deactivates_old_and_old_widget_calls_403(business, owner_client):
    old = WidgetKey.objects.get(business=business)
    rotated = owner_client.post(f"/api/v1/dashboard/settings/widget-keys/{old.id}/rotate/")
    assert rotated.status_code == 201
    new_key = rotated.json()
    assert new_key["public_key"] != old.public_key and new_key["is_active"] is True
    old.refresh_from_db()
    assert old.is_active is False
    client = APIClient()
    assert (
        client.get("/api/v1/chat/widget-config/", HTTP_X_WIDGET_KEY=old.public_key).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/chat/widget-config/", HTTP_X_WIDGET_KEY=new_key["public_key"]
        ).status_code
        == 200
    )
    listed = owner_client.get("/api/v1/dashboard/settings/widget-keys/").json()
    assert {row["public_key"] for row in listed} == {old.public_key, new_key["public_key"]}


def test_agent_cannot_patch_403_but_can_read(business, owner_client, agent_client, other_business):
    assert agent_client.get("/api/v1/dashboard/settings/widget/").status_code == 200
    assert agent_client.get("/api/v1/dashboard/settings/business/").status_code == 200
    assert agent_client.get("/api/v1/dashboard/settings/widget-keys/").status_code == 200
    assert (
        agent_client.patch(
            "/api/v1/dashboard/settings/widget/", {"brand_color": "#0E6B57"}, format="json"
        ).status_code
        == 403
    )
    assert (
        agent_client.patch(
            "/api/v1/dashboard/settings/business/", {"name": "Hacked"}, format="json"
        ).status_code
        == 403
    )
    logo = SimpleUploadedFile("logo.png", png_bytes(), content_type="image/png")
    assert (
        agent_client.post(
            "/api/v1/dashboard/settings/logo/", {"logo": logo}, format="multipart"
        ).status_code
        == 403
    )
    key = WidgetKey.objects.get(business=business)
    assert (
        agent_client.post(f"/api/v1/dashboard/settings/widget-keys/{key.id}/rotate/").status_code
        == 403
    )
    other = Business.objects.create(name="Other Settings", slug="other-settings")
    other_key = WidgetKey.objects.create(business=other, name="Other")
    from apps.tenants.models import BusinessMember
    from tests.conftest import make_business_client, make_user

    other_owner = make_user("settings-other@example.com", "Other Owner")
    BusinessMember.objects.create(business=other, user=other_owner, role="owner")
    other_client = make_business_client(other_owner, other)
    assert (
        other_client.patch(
            f"/api/v1/dashboard/settings/widget-keys/{other_key.id}/",
            {"allowed_domains": ["other.example"]},
            format="json",
        ).status_code
        == 200
    )
    assert (
        owner_client.patch(
            f"/api/v1/dashboard/settings/widget-keys/{other_key.id}/",
            {"allowed_domains": ["x.example"]},
            format="json",
        ).status_code
        == 404
    )
