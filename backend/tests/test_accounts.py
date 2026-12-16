import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

PASSWORD = "V7t!qR2mZx9#"


@pytest.fixture
def client():
    return APIClient()


def register(client, email="rahim@example.com", full_name="Rahim", phone="01712345678"):
    return client.post(
        "/api/v1/auth/register/",
        {"email": email, "password": PASSWORD, "full_name": full_name, "phone": phone},
        format="json",
    )


def auth_client(client, email, password=PASSWORD):
    r = client.post("/api/v1/auth/token/", {"email": email, "password": password}, format="json")
    assert r.status_code == 200
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.json()['access']}")
    return client


def test_register_returns_tokens_and_email_login_works(client):
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "rahim@example.com"
    assert body["access"] and body["refresh"]
    assert "password" not in body["user"]
    auth_client(client, "rahim@example.com")
    me = client.get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert me.json()["full_name"] == "Rahim"


def test_duplicate_email_400(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 400


def test_invalid_phone_400(client):
    r = register(client, phone="12345")
    assert r.status_code == 400
    assert "phone" in r.json()


def test_bangla_full_name_roundtrips(client):
    r = register(client, full_name="রহিম উদ্দিন")
    assert r.status_code == 201
    auth_client(client, "rahim@example.com")
    assert client.get("/api/v1/auth/me/").json()["full_name"] == "রহিম উদ্দিন"


def test_address_crud_default_and_isolation(client):
    register(client, email="a@example.com")
    register(client, email="b@example.com")
    auth_client(client, "a@example.com")
    client.post(
        "/api/v1/addresses/",
        {
            "label": "Home",
            "recipient_name": "A",
            "phone": "01712345678",
            "division": "Dhaka",
            "district": "Dhaka",
            "upazila": "Dhanmondi",
            "details": "House 1",
            "is_default": True,
        },
        format="json",
    )
    r1 = client.post(
        "/api/v1/addresses/",
        {
            "label": "Office",
            "recipient_name": "A",
            "phone": "01712345678",
            "division": "Dhaka",
            "district": "Dhaka",
            "upazila": "Gulshan",
            "details": "Road 2",
            "is_default": True,
        },
        format="json",
    )
    assert r1.status_code == 201
    first_id = r1.json()["id"]
    others = [a for a in client.get("/api/v1/addresses/").json()["results"] if a["id"] != first_id]
    assert all(a["is_default"] is False for a in others)
    bad = client.post(
        "/api/v1/addresses/",
        {
            "label": "X",
            "recipient_name": "A",
            "phone": "123",
            "division": "Dhaka",
            "district": "Dhaka",
            "upazila": "X",
            "details": "Y",
        },
        format="json",
    )
    assert bad.status_code == 400
    client2 = auth_client(APIClient(), "b@example.com")
    assert client2.get(f"/api/v1/addresses/{first_id}/").status_code == 404
    assert client2.patch(f"/api/v1/addresses/{first_id}/", {"label": "Hacked"}).status_code == 404
    assert client2.get("/api/v1/addresses/").json()["results"] == []
    assert client.delete(f"/api/v1/addresses/{first_id}/").status_code == 204
