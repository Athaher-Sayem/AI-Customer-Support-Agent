from pathlib import Path

from django.core.files.base import ContentFile

from apps.common import embeddings
from apps.knowledge.chunking import chunk_pages
from apps.knowledge.extractors import ExtractedPage
from apps.knowledge.models import Chunk, Document, KnowledgeSource

from .clone import validate_repo_url
from .models import RepoSnapshot

MAX_FILES = 200
MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 5 * 1024 * 1024
SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv"}


def _candidate_docs(repo_dir: Path):
    found = []
    for path in sorted(repo_dir.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            relative = path.relative_to(repo_dir).as_posix()
        except ValueError:
            continue
        parts = relative.split("/")
        if any(part in SKIP_DIRS for part in parts):
            continue
        lowered = path.name.lower()
        is_doc = (
            (len(parts) == 1 and lowered.startswith("readme"))
            or (parts[0] == "docs" and lowered.endswith(".md"))
            or lowered == "openapi.json"
            or lowered.endswith(".md")
        )
        if not is_doc or path.stat().st_size > MAX_FILE_BYTES:
            continue
        found.append((relative, path))
        if len(found) >= MAX_FILES:
            break
    return found


def import_repo_docs(connection, repo_dir) -> int:
    owner, repo = validate_repo_url(connection.repo_url)
    root = Path(repo_dir)
    latest = (
        RepoSnapshot.objects.filter(connection=connection).order_by("-created_at", "-id").first()
    )
    commit_sha = latest.commit_sha if latest else ""
    source, _ = KnowledgeSource.objects.update_or_create(
        business=connection.business,
        kind="repo",
        name=f"repo:{owner}/{repo}",
        defaults={
            "metadata": {
                "connection_id": connection.id,
                "repo_url": connection.repo_url,
            }
        },
    )
    Document.objects.for_business(connection.business).filter(source=source).delete()
    total_bytes = 0
    total_chunks = 0
    for relative, path in _candidate_docs(root):
        data = path.read_bytes()
        total_bytes += len(data)
        if total_bytes > MAX_TOTAL_BYTES:
            break
        text = data.decode("utf-8", errors="replace")
        if not text.strip():
            continue
        document = Document.objects.create(
            business=connection.business,
            source=source,
            title=relative[:255],
            file_type="md",
            status="processing",
            progress_stage="understanding",
            metadata={"repo_relative_path": relative, "commit_sha": commit_sha},
        )
        safe_name = relative.replace("/", "__")[:180]
        document.file.save(safe_name, ContentFile(data), save=False)
        document.save()
        drafts = chunk_pages([ExtractedPage(text=text)])
        if not drafts:
            document.status = "ready"
            document.progress_stage = "ready"
            document.save(update_fields=["status", "progress_stage", "updated_at"])
            continue
        vectors = embeddings.get_embedding_client().embed_texts([draft.text for draft in drafts])
        Chunk.objects.bulk_create(
            [
                Chunk(
                    business=connection.business,
                    source=source,
                    document=document,
                    text=draft.text,
                    language=draft.language,
                    embedding=vector,
                    source_title=relative[:255],
                    page=None,
                    chunk_index=draft.chunk_index,
                    token_count=draft.token_count,
                    metadata={"commit_sha": commit_sha},
                )
                for draft, vector in zip(drafts, vectors, strict=True)
            ]
        )
        total_chunks += len(drafts)
        document.status = "ready"
        document.progress_stage = "ready"
        document.save(update_fields=["status", "progress_stage", "updated_at"])
    return total_chunks
