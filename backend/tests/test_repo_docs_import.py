import shutil

import pytest

from apps.ingestion.docs_import import import_repo_docs
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from tests.ingestion_helpers import REPO_FIXTURES, make_connection

pytestmark = pytest.mark.django_db


def test_import_repo_docs_creates_repo_source_documents_and_chunks_tagged_repo(
    business, fake_embeddings
):
    connection = make_connection(business)
    chunks = import_repo_docs(connection, REPO_FIXTURES / "node_prisma_shop")
    assert chunks > 0
    source = KnowledgeSource.objects.for_business(business).get(kind="repo")
    assert source.name == "repo:acme/node-prisma-shop"
    titles = set(source.documents.values_list("title", flat=True))
    assert "README.md" in titles
    assert "docs/shipping.md" in titles
    assert all(doc.status == "ready" for doc in source.documents.all())
    stored = Chunk.objects.for_business(business).filter(source=source)
    assert stored.count() == chunks
    shipping = stored.filter(source_title="docs/shipping.md").first()
    assert shipping is not None
    assert "3-5 business days" in shipping.text
    assert shipping.document.title == "docs/shipping.md"
    assert "commit_sha" in shipping.metadata


def test_repo_docs_import_skips_large_node_modules_and_respects_limits(
    business, fake_embeddings, tmp_path
):
    repo = tmp_path / "repo"
    (repo / "docs").mkdir(parents=True)
    (repo / "node_modules" / "pkg").mkdir(parents=True)
    (repo / "vendor").mkdir()
    (repo / "README.md").write_text("# Shop\n\nSupport hours 9am to 6pm.", encoding="utf-8")
    (repo / "docs" / "returns.md").write_text("Returns within 7 days.", encoding="utf-8")
    (repo / "node_modules" / "pkg" / "README.md").write_text("SHOULD NOT APPEAR", encoding="utf-8")
    (repo / "vendor" / "lib.md").write_text("VENDOR SHOULD NOT APPEAR", encoding="utf-8")
    (repo / "docs" / "huge.md").write_text("x" * (1024 * 1024 + 10), encoding="utf-8")
    connection = make_connection(business)
    chunks = import_repo_docs(connection, repo)
    assert chunks > 0
    source = KnowledgeSource.objects.for_business(business).get(kind="repo")
    texts = " ".join(source.chunks.values_list("text", flat=True))
    assert "Support hours" in texts
    assert "Returns within 7 days" in texts
    assert "SHOULD NOT APPEAR" not in texts
    assert "VENDOR SHOULD NOT APPEAR" not in texts
    assert "huge.md" not in set(source.documents.values_list("title", flat=True))


def test_reimport_replaces_documents_instead_of_duplicating(business, fake_embeddings, tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(REPO_FIXTURES / "node_prisma_shop", repo)
    connection = make_connection(business)
    first_chunks = import_repo_docs(connection, repo)
    first_docs = Document.objects.for_business(business).count()
    (repo / "docs" / "shipping.md").write_text(
        "Updated delivery: inside Dhaka 12 hours.", encoding="utf-8"
    )
    second_chunks = import_repo_docs(connection, repo)
    assert Document.objects.for_business(business).count() == first_docs
    assert Chunk.objects.for_business(business).count() == second_chunks
    texts = " ".join(Chunk.objects.for_business(business).values_list("text", flat=True))
    assert "Updated delivery" in texts
    assert first_chunks > 0
