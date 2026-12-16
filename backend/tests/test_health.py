import pytest


@pytest.mark.django_db
def test_health(api_client):
    r = api_client.get("/api/health/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_user_model_uses_email():
    from django.contrib.auth import get_user_model

    assert get_user_model().USERNAME_FIELD == "email"
