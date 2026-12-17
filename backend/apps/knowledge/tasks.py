from celery import shared_task
from django.db import transaction

from apps.common import embeddings

from .chunking import chunk_pages
from .extractors import extract_pages
from .models import Chunk, Document


@shared_task
def process_document_task(document_id: int) -> str:
    document = Document.objects.select_related("source").filter(pk=document_id).first()
    if document is None:
        return "missing"
    try:
        document.status = "processing"
        document.progress_stage = "reading"
        document.error_message = ""
        document.save(update_fields=["status", "progress_stage", "error_message", "updated_at"])

        pages = extract_pages(document)

        document.progress_stage = "understanding"
        document.save(update_fields=["progress_stage", "updated_at"])

        drafts = chunk_pages(pages)
        vectors = (
            embeddings.get_embedding_client().embed_texts([draft.text for draft in drafts])
            if drafts
            else []
        )
        chunks = [
            Chunk(
                business_id=document.business_id,
                source_id=document.source_id,
                document=document,
                text=draft.text,
                language=draft.language,
                embedding=vector,
                source_title=document.title,
                page=draft.page,
                chunk_index=draft.chunk_index,
                token_count=draft.token_count,
                metadata={},
            )
            for draft, vector in zip(drafts, vectors, strict=True)
        ]
        with transaction.atomic():
            Chunk.objects.filter(business_id=document.business_id, document=document).delete()
            Chunk.objects.bulk_create(chunks)
            document.status = "ready"
            document.progress_stage = "ready"
            document.page_count = len(pages)
            document.error_message = ""
            document.metadata = {**(document.metadata or {}), "chunk_count": len(chunks)}
            document.save(
                update_fields=[
                    "status",
                    "progress_stage",
                    "page_count",
                    "error_message",
                    "metadata",
                    "updated_at",
                ]
            )
        return "ready"
    except Exception as exc:  # noqa: BLE001
        document.status = "failed"
        document.progress_stage = "failed"
        document.error_message = (str(exc) or exc.__class__.__name__)[:500]
        document.save(update_fields=["status", "progress_stage", "error_message", "updated_at"])
        return "failed"
