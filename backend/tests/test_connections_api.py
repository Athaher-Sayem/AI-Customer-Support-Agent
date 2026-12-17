import pytest
from django.db import connection as dj_connection

from apps.ingestion.models import DataSourceConnection, SchemaMapping
from tests.conftest import make_business_client, make_user
from tests.ingestion_helpers import (
    make_connection,
    make_mapping,
    make_snapshot,
    ns_schema,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def patched_start(monkeypatch):
    calls = []

    def fake_start(connection_id):
        calls.append(connection_id)
        return connection_id

    monkeypatch.setattr("apps.ingestion.views.start_connection_pipeline", fake_start)
    return calls


def valid_payload(**extra):
    payload = {
        "repo_url": "https://github.com/acme/node-prisma-shop",
        "branch": "main",
        "repo_token": "ghp_secret_token_xyz",
        "db_engine": "postgresql",
        "db_host": "localhost",
        "db_port": 5432,
        "db_name": "shop",
        "db_user": "readonly",
        "db_password": "db-secret-pass-xyz",
    }
    payload.update(extra)
    return payload


def test_create_connection_encrypts_credentials_and_never_returns_or_logs_them(
    business, owner_client, patched_start, caplog
):
    caplog.set_level("DEBUG")
    response = owner_client.post("/api/v1/dashboard/connections/", valid_payload(), format="json")
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == "pending"
    serialized = str(body)
    assert "ghp_secret_token_xyz" not in serialized
    assert "db-secret-pass-xyz" not in serialized
    assert "repo_token" not in body and "db_password" not in body
    connection = DataSourceConnection.objects.get(pk=body["id"])
    assert connection.business_id == business.id
    assert connection.repo_token == "ghp_secret_token_xyz"
    assert connection.db_password == "db-secret-pass-xyz"
    with dj_connection.cursor() as cursor:
        cursor.execute(
            "SELECT repo_token, db_password FROM ingestion_datasourceconnection WHERE id = %s",
            [connection.id],
        )
        raw_token, raw_password = cursor.fetchone()
    assert "ghp_secret_token_xyz" not in raw_token
    assert "db-secret-pass-xyz" not in raw_password
    assert patched_start == [connection.id]
    assert "ghp_secret_token_xyz" not in caplog.text
    assert "db-secret-pass-xyz" not in caplog.text

    listed = owner_client.get("/api/v1/dashboard/connections/")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [connection.id]
    assert "db_password" not in listed.json()[0]
    detail = owner_client.get(f"/api/v1/dashboard/connections/{connection.id}/")
    assert detail.status_code == 200
    assert detail.json()["schema_snapshot"] is None
    assert detail.json()["stack_report"] == {}
    assert "ghp_secret_token_xyz" not in detail.content.decode()
    assert "db-secret-pass-xyz" not in detail.content.decode()


def test_invalid_repo_url_400(business, owner_client, patched_start):
    bad = owner_client.post(
        "/api/v1/dashboard/connections/",
        valid_payload(repo_url="https://github.com.evil.com/a/b"),
        format="json",
    )
    assert bad.status_code == 400
    assert "repo_url" in bad.json()
    assert DataSourceConnection.objects.count() == 0
    assert patched_start == []


def test_agent_cannot_create_connection_403(business, agent_client, patched_start):
    assert (
        agent_client.post(
            "/api/v1/dashboard/connections/",
            {"repo_url": "https://github.com/acme/shop"},
            format="json",
        ).status_code
        == 403
    )
    assert agent_client.get("/api/v1/dashboard/connections/").status_code == 200
    assert patched_start == []


def test_edit_mapping_validates_against_snapshot_and_confirm_requires_required_concepts(
    business, owner_client, patched_start
):
    connection = make_connection(business, status="mapping_ready")
    make_snapshot(connection, ns_schema())
    base = "/api/v1/dashboard/connections"
    invalid = owner_client.post(
        f"{base}/{connection.id}/mapping/",
        {"mappings": [{"concept": "orders", "table_name": "not_in_schema", "column_name": "id"}]},
        format="json",
    )
    assert invalid.status_code == 400
    assert any("not_in_schema" in error for error in invalid.json()["errors"])

    partial = owner_client.post(
        f"{base}/{connection.id}/mapping/",
        {
            "mappings": [
                {
                    "concept": "orders",
                    "table_name": "ns_orders",
                    "column_name": "id",
                    "confidence": 0.9,
                },
                {
                    "concept": "total",
                    "table_name": "ns_orders",
                    "column_name": "total",
                    "confidence": 0.9,
                },
            ]
        },
        format="json",
    )
    assert partial.status_code == 200
    confirm_missing = owner_client.post(f"{base}/{connection.id}/confirm/")
    assert confirm_missing.status_code == 400
    errors = " ".join(confirm_missing.json()["errors"])
    assert "customers" in errors and "order_status" in errors

    all_entries = [
        {
            "concept": "customers",
            "table_name": "ns_customers",
            "column_name": "id",
            "confidence": 0.9,
        },
        {
            "concept": "products",
            "table_name": "ns_products",
            "column_name": "id",
            "confidence": 0.9,
        },
        {"concept": "orders", "table_name": "ns_orders", "column_name": "id", "confidence": 0.9},
        {
            "concept": "order_items",
            "table_name": "ns_order_items",
            "column_name": "id",
            "confidence": 0.9,
        },
        {
            "concept": "order_status",
            "table_name": "ns_orders",
            "column_name": "status",
            "config": {"value_map": {"delivered": ["completed"]}},
            "confidence": 0.85,
        },
        {"concept": "total", "table_name": "ns_orders", "column_name": "total", "confidence": 0.9},
    ]
    saved = owner_client.post(
        f"{base}/{connection.id}/mapping/", {"mappings": all_entries}, format="json"
    )
    assert saved.status_code == 200, saved.content
    confirmed = owner_client.post(f"{base}/{connection.id}/confirm/")
    assert confirmed.status_code == 200, confirmed.content
    body = confirmed.json()
    assert body["status"] == "confirmed"
    assert all(row["confirmed"] for row in body["mappings"])
    connection.refresh_from_db()
    assert connection.status == "confirmed"
    assert SchemaMapping.objects.filter(connection=connection, confirmed=True).count() == 6


def test_patch_mapping_after_confirm_rejected_until_resync(business, owner_client, patched_start):
    connection = make_connection(business, status="confirmed")
    make_snapshot(connection, ns_schema())
    make_mapping(connection, "orders", "ns_orders", "id", confirmed=True)
    response = owner_client.post(
        f"/api/v1/dashboard/connections/{connection.id}/mapping/",
        {"mappings": [{"concept": "orders", "table_name": "ns_orders", "column_name": "id"}]},
        format="json",
    )
    assert response.status_code == 400
    resync = owner_client.post(f"/api/v1/dashboard/connections/{connection.id}/resync/")
    assert resync.status_code == 200
    assert patched_start == [connection.id]
    assert SchemaMapping.objects.filter(connection=connection, concept="orders").exists()


def test_cross_business_connection_404(business, other_business, owner_client, patched_start):
    connection = make_connection(business, status="confirmed")
    other_user = make_user("other-ingest@example.com", "Other Owner")
    from apps.tenants.models import BusinessMember

    BusinessMember.objects.create(business=other_business, user=other_user, role="owner")
    other_client = make_business_client(other_user, other_business)
    assert other_client.get(f"/api/v1/dashboard/connections/{connection.id}/").status_code == 404
    assert (
        other_client.post(f"/api/v1/dashboard/connections/{connection.id}/confirm/").status_code
        == 404
    )
    assert other_client.get("/api/v1/dashboard/connections/").json() == []
    assert other_client.get("/api/v1/dashboard/tickets/").status_code == 200


def test_unauthenticated_and_missing_business_header_rejected(business, owner_client):
    from rest_framework.test import APIClient

    assert APIClient().get("/api/v1/dashboard/connections/").status_code == 401
    user = make_user("nobiz@example.com", "No Biz")
    client = APIClient()
    client.force_authenticate(user=user)
    client.defaults["HTTP_X_BUSINESS_ID"] = str(business.id)
    assert client.get("/api/v1/dashboard/connections/").status_code == 403
    assert owner_client.get("/api/v1/dashboard/connections/").status_code == 200
