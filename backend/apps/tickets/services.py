from django.conf import settings
from django.db import transaction
from django.utils import timezone
from pgvector.django import CosineDistance

from apps.common import embeddings
from apps.knowledge.faq import get_or_create_faq_source, sync_faq_chunk
from apps.knowledge.models import FAQEntry

from .models import UnansweredQuestion


class AlreadyAnswered(Exception):
    pass


def _embed_question(text: str):
    try:
        return embeddings.get_embedding_client().embed_query(text)
    except Exception:  # noqa: BLE001 - never lose the question if embeddings fail
        return None


def record_unanswered(
    business, question: str, *, language: str = "en", source_message=None
) -> UnansweredQuestion:
    question = (question or "").strip()
    vector = _embed_question(question)
    now = timezone.now()
    if vector is not None:
        nearest = (
            UnansweredQuestion.objects.for_business(business)
            .filter(status="open", embedding__isnull=False)
            .annotate(distance=CosineDistance("embedding", vector))
            .order_by("distance", "id")
            .first()
        )
        if nearest is not None:
            similarity = 1.0 - float(nearest.distance)
            if similarity >= float(settings.UNANSWERED_CLUSTER_SIMILARITY):
                nearest.count += 1
                nearest.last_seen = now
                if (
                    question
                    and question != nearest.question
                    and question not in nearest.variants
                    and len(nearest.variants) < 20
                ):
                    nearest.variants = [*nearest.variants, question]
                if source_message is not None and nearest.source_message_id is None:
                    nearest.source_message = source_message
                nearest.save(update_fields=["count", "last_seen", "variants", "source_message"])
                return nearest
    return UnansweredQuestion.objects.create(
        business=business,
        question=question,
        language=language,
        embedding=vector,
        source_message=source_message,
        last_seen=now,
    )


@transaction.atomic
def promote_unanswered(
    row: UnansweredQuestion,
    *,
    answer_en: str = "",
    answer_bn: str = "",
    question_en: str | None = None,
    question_bn: str | None = None,
) -> FAQEntry:
    if row.status != "open":
        raise AlreadyAnswered("This question cluster is already answered or ignored.")
    answer_en = (answer_en or "").strip()
    answer_bn = (answer_bn or "").strip()
    if not answer_en and not answer_bn:
        raise ValueError("At least one answer is required.")
    q_en = (
        question_en
        if question_en is not None
        else (row.question if row.language in ("en", "banglish") else "")
    ).strip()
    q_bn = (
        question_bn if question_bn is not None else (row.question if row.language == "bn" else "")
    ).strip()
    if not q_en and not q_bn:
        q_en = row.question
    source = get_or_create_faq_source(row.business)
    faq = FAQEntry.objects.create(
        business=row.business,
        source=source,
        question_en=q_en,
        question_bn=q_bn,
        answer_en=answer_en,
        answer_bn=answer_bn,
    )
    faq.full_clean()
    sync_faq_chunk(faq)
    row.status = "answered"
    row.resolved_faq = faq
    row.save(update_fields=["status", "resolved_faq"])
    return faq


def ignore_unanswered(row: UnansweredQuestion) -> UnansweredQuestion:
    if row.status == "open":
        row.status = "ignored"
        row.save(update_fields=["status"])
    return row
