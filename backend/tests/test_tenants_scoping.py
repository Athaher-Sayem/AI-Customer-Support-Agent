import pytest
from django.contrib.auth import get_user_model
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from apps.common.permissions import IsBusinessMember, IsBusinessOwner
from apps.tenants.models import Business, BusinessMember, WidgetKey

pytestmark = pytest.mark.django_db

User = get_user_model()
PASSWORD = "V7t!qR2mZx9#"


def make_user(email):
    return User.objects.create_user(email=email, password=PASSWORD, full_name="Owner")


def drf_request(user, business_id=None):
    headers = {}
    if business_id is not None:
        headers["HTTP_X_BUSINESS_ID"] = str(business_id)
    raw = APIRequestFactory().get("/", **headers)
    req = Request(raw)
    req._user = user
    return req


def test_create_business_makes_owner_and_default_widget_key():
    user = make_user("owner@example.com")
    client = APIClient()
    client.force_authenticate(user=user)
    r = client.post(
        "/api/v1/businesses/",
        {"name": "Demo Store", "name_bn": "ডেমো স্টোর", "escalation_email": "help@demo.local"},
        format="json",
    )
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["slug"] == "demo-store"
    assert body["role"] == "owner"
    business = Business.objects.get(pk=body["id"])
    assert BusinessMember.objects.filter(business=business, user=user, role="owner").exists()
    key = WidgetKey.objects.get(business=business)
    assert key.public_key.startswith("wk_") and key.is_active is True
    assert key.allowed_domains == []


def test_slug_collision_gets_suffix():
    user = make_user("owner2@example.com")
    Business.objects.create(name="Demo Store", slug="demo-store")
    client = APIClient()
    client.force_authenticate(user=user)
    r = client.post("/api/v1/businesses/", {"name": "Demo Store"}, format="json")
    assert r.status_code == 201
    assert r.json()["slug"] == "demo-store-2"


def test_list_only_returns_my_businesses_and_detail_is_member_only():
    user = make_user("a@example.com")
    other = make_user("b@example.com")
    mine = Business.objects.create(name="Mine", slug="mine")
    theirs = Business.objects.create(name="Theirs", slug="theirs")
    BusinessMember.objects.create(business=mine, user=user, role="owner")
    BusinessMember.objects.create(business=theirs, user=other, role="owner")
    client = APIClient()
    client.force_authenticate(user=user)
    listed = client.get("/api/v1/businesses/")
    assert listed.status_code == 200
    results = listed.json()["results"] if isinstance(listed.json(), dict) else listed.json()
    assert [b["slug"] for b in results] == ["mine"]
    assert client.get(f"/api/v1/businesses/{mine.id}/").status_code == 200
    assert client.get(f"/api/v1/businesses/{theirs.id}/").status_code == 404
    assert APIClient().get("/api/v1/businesses/").status_code == 401


def test_member_header_of_other_business_forbidden():
    user = make_user("a@example.com")
    a = Business.objects.create(name="A", slug="a")
    b = Business.objects.create(name="B", slug="b")
    BusinessMember.objects.create(business=a, user=user, role="owner")
    BusinessMember.objects.create(business=b, user=make_user("b@example.com"), role="owner")
    perm = IsBusinessMember()
    ok_req = drf_request(user, a.id)
    assert perm.has_permission(ok_req, None) is True
    assert ok_req.business == a and ok_req.business_role == "owner"
    assert perm.has_permission(drf_request(user, b.id), None) is False
    assert perm.has_permission(drf_request(user), None) is False
    bad = APIRequestFactory().get("/", HTTP_X_BUSINESS_ID="not-an-int")
    bad_req = Request(bad)
    bad_req._user = user
    assert perm.has_permission(bad_req, None) is False


def test_agent_role_is_member_not_owner():
    user = make_user("agent@example.com")
    business = Business.objects.create(name="Shop", slug="shop")
    BusinessMember.objects.create(business=business, user=user, role="agent")
    req = drf_request(user, business.id)
    assert IsBusinessMember().has_permission(req, None) is True
    assert req.business_role == "agent"
    req2 = drf_request(user, business.id)
    assert IsBusinessOwner().has_permission(req2, None) is False
    req3 = drf_request(user, business.id)
    assert IsBusinessMember().has_permission(req3, None) is True
    assert not hasattr(req3, "business_role") or req3.business_role == "agent"
