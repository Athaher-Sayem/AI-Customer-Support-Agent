import pytest

from apps.ingestion.introspection import WRITE_WARNING, IntrospectionResult
from apps.ingestion.models import IngestionEvent, SchemaSnapshot
from apps.ingestion.pipeline import repo_dir_for, run_pipeline, start_connection_pipeline
from apps.knowledge.models import KnowledgeSource
from tests.ingestion_helpers import copy_fixture, make_connection

pytestmark = pytest.mark.django_db


def _mapping_response_json():
    import json

    return json.dumps(
        {
            "mappings": [
                {
                    "concept": "customers",
                    "table_name": "User",
                    "column_name": "id",
                    "confidence": 0.9,
                },
                {
                    "concept": "products",
                    "table_name": "Product",
                    "column_name": "id",
                    "confidence": 0.9,
                },
                {
                    "concept": "orders",
                    "table_name": "orders",
                    "column_name": "id",
                    "confidence": 0.9,
                },
                {
                    "concept": "order_items",
                    "table_name": "order_items",
                    "column_name": "id",
                    "confidence": 0.9,
                },
                {
                    "concept": "order_status",
                    "table_name": "orders",
                    "column_name": "status",
                    "confidence": 0.9,
                },
                {
                    "concept": "total",
                    "table_name": "orders",
                    "column_name": "total",
                    "confidence": 0.9,
                },
            ]
        }
    )


def _setup_fakes(monkeypatch, fake_llm, clone_name="node_prisma_shop"):
    from tests.conftest import llm_response

    monkeypatch.setattr(
        "apps.ingestion.clone.clone_repo",
        lambda url, branch, dest, token=None, **kwargs: _copy_and_stats(clone_name, dest),
    )
    fake_llm([llm_response(_mapping_response_json())])


def _copy_and_stats(clone_name, dest):
    from apps.ingestion.clone import CloneStats

    dest.mkdir(parents=True, exist_ok=True)
    runner = copy_fixture(clone_name)
    runner(["git", "clone", str(dest)])
    return CloneStats(
        commit_sha="a" * 40,
        file_count=7,
        size_bytes=12345,
        repo_dir=dest,
    )


def test_pipeline_happy_path_sets_statuses_and_creates_snapshots_and_mappings(
    business, fake_embeddings, fake_llm, monkeypatch
):
    _setup_fakes(monkeypatch, fake_llm)
    connection = make_connection(business)
    status = run_pipeline(connection.id)
    assert status == "mapping_ready"
    connection.refresh_from_db()
    assert connection.status == "mapping_ready"
    assert connection.error_message == ""
    assert connection.last_synced_at is not None
    snapshot = connection.repo_snapshots.order_by("-created_at", "-id").first()
    assert snapshot.stack_report["language"] == "typescript"
    assert snapshot.stack_report["framework"] == "express"
    assert snapshot.stack_report["orm"] == "prisma"
    merged = SchemaSnapshot.objects.filter(connection=connection, source="merged").first()
    assert merged is not None
    assert "orders" in {table["name"] for table in merged.canonical["tables"]}
    assert connection.mappings.count() >= 6
    steps = set(IngestionEvent.objects.filter(connection=connection).values_list("step", flat=True))
    assert {"clone", "detect", "extract", "docs", "merge", "propose"} <= steps
    repo_source = KnowledgeSource.objects.for_business(business).filter(kind="repo").first()
    assert repo_source is not None
    assert repo_source.documents.filter(status="ready").count() >= 2
    assert not repo_dir_for(connection.id).exists()


def test_pipeline_without_db_skips_introspection_and_write_warning(
    business, fake_embeddings, fake_llm, monkeypatch
):
    _setup_fakes(monkeypatch, fake_llm)
    connection = make_connection(business)
    run_pipeline(connection.id)
    connection.refresh_from_db()
    assert connection.status == "mapping_ready"
    assert connection.has_write_access is None
    assert connection.write_access_warning == ""
    assert not IngestionEvent.objects.filter(connection=connection, step="introspect").exists()


def test_pipeline_introspection_saves_write_access_warning(
    business, fake_embeddings, fake_llm, monkeypatch
):
    _setup_fakes(monkeypatch, fake_llm)
    from apps.ingestion.concepts import CanonicalColumn, CanonicalSchema, CanonicalTable

    live_schema = CanonicalSchema(
        tables=[
            CanonicalTable(
                name="live_orders",
                columns=[CanonicalColumn(name="id", type="integer", primary_key=True)],
                primary_key=["id"],
            )
        ]
    )
    captured = {}

    def fake_introspect(creds):
        captured["engine"] = creds.engine
        return IntrospectionResult(
            schema=live_schema,
            has_write_access=True,
            warning=WRITE_WARNING,
            server_version="PostgreSQL 16",
        )

    monkeypatch.setattr("apps.ingestion.pipeline.introspect_database", fake_introspect)
    connection = make_connection(
        business,
        db_engine="postgresql",
        db_host="localhost",
        db_port=5432,
        db_name="shop",
        db_user="writer",
        db_password="writer-pass",
    )
    run_pipeline(connection.id)
    connection.refresh_from_db()
    assert connection.status == "mapping_ready"
    assert connection.has_write_access is True
    assert connection.write_access_warning == WRITE_WARNING
    assert captured["engine"] == "postgresql"
    assert SchemaSnapshot.objects.filter(connection=connection, source="live").exists()
    merged = SchemaSnapshot.objects.filter(connection=connection, source="merged").first()
    assert {"orders", "live_orders"} <= {t["name"] for t in merged.canonical["tables"]}


def test_pipeline_failure_sets_failed_with_sanitized_message_and_cleans_temp_dir(
    business, fake_embeddings, monkeypatch
):
    secret = "ghp_failure_secret_token"

    def broken_clone(url, branch, dest, token=None, **kwargs):
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "partial.txt").write_text("partial", encoding="utf-8")
        raise RuntimeError(f"clone failed using {secret}")

    monkeypatch.setattr("apps.ingestion.clone.clone_repo", broken_clone)
    connection = make_connection(business, repo_token=secret)
    status = run_pipeline(connection.id)
    assert status == "failed"
    connection.refresh_from_db()
    assert connection.status == "failed"
    assert secret not in connection.error_message
    assert "***" in connection.error_message
    event = IngestionEvent.objects.filter(connection=connection, level="error").first()
    assert event is not None
    assert secret not in event.message
    assert not repo_dir_for(connection.id).exists()


def test_start_pipeline_resets_status_and_runs_task(
    business, fake_embeddings, fake_llm, monkeypatch
):
    _setup_fakes(monkeypatch, fake_llm)
    connection = make_connection(business, status="failed", error_message="old error")
    result = start_connection_pipeline(connection.id)
    assert result is not None
    connection.refresh_from_db()
    assert connection.status == "mapping_ready"
    assert connection.error_message == ""
