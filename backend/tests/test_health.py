import pytest

from apps.common import views as health_views


@pytest.mark.django_db
def test_health(api_client):
    r = api_client.get("/api/health/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok", "cache": "ok"}


@pytest.mark.django_db
def test_health_cache_degraded_still_ok(api_client, monkeypatch):
    def broken_cache(*args, **kwargs):
        raise RuntimeError("cache down")

    monkeypatch.setattr(health_views.cache, "set", broken_cache)
    response = api_client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok", "cache": "degraded"}


@pytest.mark.django_db
def test_health_503_when_db_down(api_client, monkeypatch):
    class BrokenCursor:
        def __enter__(self):
            raise RuntimeError("db down with sensitive details")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(health_views.connection, "cursor", lambda: BrokenCursor())
    response = api_client.get("/api/health/")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable" and body["db"] == "error"
    assert "sensitive" not in response.content.decode()


def test_user_model_uses_email():
    from django.contrib.auth import get_user_model

    assert get_user_model().USERNAME_FIELD == "email"
