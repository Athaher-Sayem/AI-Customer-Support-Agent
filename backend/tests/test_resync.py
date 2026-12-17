import shutil

import pytest

from apps.ingestion.models import IngestionEvent
from apps.ingestion.parsers import parse_prisma
from apps.ingestion.resync import resync_connection
from apps.knowledge.models import Chunk, Document
from tests.ingestion_helpers import (
    REPO_FIXTURES,
    make_connection,
    make_mapping,
    make_snapshot,
)

pytestmark = pytest.mark.django_db


def _copy_runner(source_dir, commit_sha):
    def runner(url, branch, dest, token=None, **kwargs):
        from apps.ingestion.clone import CloneStats

        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(source_dir, dest)
        return CloneStats(commit_sha=commit_sha, file_count=5, size_bytes=1000, repo_dir=dest)

    return runner


def test_sync_same_sha_skips_doc_reimport_but_refreshes_schema(business, fake_embeddings, tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(REPO_FIXTURES / "node_prisma_shop", repo)
    connection = make_connection(business, status="confirmed")
    runner = _copy_runner(repo, "sha-one")
    first = resync_connection(connection.id, clone_func=runner)
    assert first["changed"] is True
    docs = Document.objects.for_business(business).count()
    chunks = Chunk.objects.for_business(business).count()
    assert docs >= 2
    (repo / "docs" / "shipping.md").write_text("Changed words in docs.", encoding="utf-8")
    second = resync_connection(connection.id, clone_func=runner)
    assert second["changed"] is False
    assert second["docs_chunks"] == 0
    assert Document.objects.for_business(business).count() == docs
    assert Chunk.objects.for_business(business).count() == chunks
    assert connection.repo_snapshots.count() == 2
    connection.refresh_from_db()
    assert connection.last_synced_at is not None


def test_sync_new_sha_reimports_docs(business, fake_embeddings, tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(REPO_FIXTURES / "node_prisma_shop", repo)
    connection = make_connection(business, status="confirmed")
    resync_connection(connection.id, clone_func=_copy_runner(repo, "sha-one"))
    (repo / "docs" / "shipping.md").write_text(
        "New commit says delivery in 2 days.", encoding="utf-8"
    )
    result = resync_connection(connection.id, clone_func=_copy_runner(repo, "sha-two"))
    assert result["changed"] is True
    assert result["docs_chunks"] > 0
    texts = " ".join(Chunk.objects.for_business(business).values_list("text", flat=True))
    assert "delivery in 2 days" in texts


def test_removed_column_marks_mapping_needs_review_and_logs_event(
    business, fake_embeddings, tmp_path
):
    repo = tmp_path / "repo"
    shutil.copytree(REPO_FIXTURES / "node_prisma_shop", repo)
    connection = make_connection(business, status="confirmed")
    schema = parse_prisma(repo / "prisma" / "schema.prisma")
    make_snapshot(connection, schema, "merged")
    mapping = make_mapping(connection, "total", "orders", "total", confirmed=True)
    good = make_mapping(connection, "order_ref", "orders", "order_number", confirmed=True)

    # Remove the schema file so the merged schema no longer has the orders table.
    (repo / "prisma" / "schema.prisma").unlink()
    result = resync_connection(connection.id, clone_func=_copy_runner(repo, "sha-two"))
    assert "total" in result["stale_concepts"]
    assert "order_ref" in result["stale_concepts"]
    mapping.refresh_from_db()
    good.refresh_from_db()
    assert mapping.needs_review is True
    assert good.needs_review is True
    connection.refresh_from_db()
    assert connection.status == "confirmed"
    warning = IngestionEvent.objects.filter(
        connection=connection, step="resync", level="warning"
    ).first()
    assert warning is not None and "need review" in warning.message


def test_beat_schedule_has_daily_resync_entry():
    from config.celery import app

    entry = app.conf.beat_schedule.get("resync-connections-daily")
    assert entry is not None
    assert entry["task"] == "apps.ingestion.tasks.resync_all_connections"
    assert "resync_all_connections" in entry["task"]

    from apps.ingestion.tasks import resync_all_connections

    assert callable(resync_all_connections)
