import re

from django.conf import settings
from django.db import transaction

from .models import Ticket

HUMAN_REQUEST_PATTERNS = [
    re.compile(r"\b(human|agent|real person)\b", re.IGNORECASE),
    re.compile(r"\b(talk|speak) to (someone|a person)\b", re.IGNORECASE),
    re.compile(r"মানুষের সাথে", re.IGNORECASE),
    re.compile(r"এজেন্ট", re.IGNORECASE),
    re.compile(r"manush\s*er\s*(sh|s)athe", re.IGNORECASE),
    re.compile(r"manusher\s*sathe", re.IGNORECASE),
    re.compile(r"agent\s*er\s*sathe", re.IGNORECASE),
]

SENSITIVE_TOPIC_PATTERNS = [
    re.compile(
        r"\b(refund|chargeback|payment failed|charged twice|double charge|complain|complaint|fraud|scam)\b",
        re.IGNORECASE,
    ),
    re.compile(r"রিফান্ড|টাকা কাটা|টাকা দুইবার|অভিযোগ"),
    re.compile(r"refund\s*chai|taka\s*kata", re.IGNORECASE),
]

NEGATIVE_TERMS = [
    "worst",
    "terrible",
    "awful",
    "horrible",
    "useless",
    "scam",
    "unacceptable",
    "angry",
    "খারাপ",
    "জঘন্য",
    "প্রতারক",
    "প্রতারাণা",
    "অসহ্য",
    "kharap",
    "joghonyo",
    "protarona",
]

PRIORITY_BY_REASON = {
    "human_requested": "high",
    "sensitive_topic": "high",
    "negative_sentiment": "high",
    "verification_lockout": "high",
    "repeated_failure": "high",
    "unanswerable": "normal",
    "low_confidence": "normal",
    "invalid_model_output": "normal",
    "other": "normal",
}


def matches_human_request(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in HUMAN_REQUEST_PATTERNS)


def _matches_sensitive_topic(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in SENSITIVE_TOPIC_PATTERNS)


def _negative_sentiment(text: str) -> bool:
    lowered = (text or "").lower()
    found = [term for term in NEGATIVE_TERMS if term in lowered]
    if len(found) >= 2:
        return True
    return len(found) >= 1 and "!!!" in (text or "")


def _trailing_non_escalated_failures(conversation, limit: int = 2) -> int:
    recent = list(conversation.messages.filter(role="bot").order_by("-created_at", "-id")[:limit])
    return sum(
        1 for message in recent if message.answerable is False and message.needs_human is False
    )


def should_escalate(conversation, text: str, result) -> tuple[str, str] | None:
    if matches_human_request(text):
        return ("human_requested", "high")
    if _matches_sensitive_topic(text):
        return ("sensitive_topic", "high")
    tool_flags = getattr(result, "tool_flags", set()) or set()
    if "connector_error" in tool_flags:
        return ("other", "high")
    if (conversation.failed_attempts or 0) >= 5 or "lockout" in tool_flags:
        return ("verification_lockout", "high")
    if _negative_sentiment(text):
        return ("negative_sentiment", "high")
    if result.answerable is False and _trailing_non_escalated_failures(conversation) >= 2:
        return ("repeated_failure", "high")
    if getattr(result, "model_output_invalid", False):
        return ("invalid_model_output", "normal")
    if result.answerable is False:
        return ("unanswerable", "normal")
    if float(result.confidence or 0) < float(settings.RAG_MIN_CONFIDENCE):
        return ("low_confidence", "normal")
    return None


@transaction.atomic
def escalate(conversation, reason: str, priority: str | None = None) -> Ticket:
    existing = (
        Ticket.objects.for_business(conversation.business)
        .filter(conversation=conversation, status__in=["open", "assigned"])
        .order_by("id")
        .first()
    )
    if existing is not None:
        return existing
    ticket = Ticket.objects.create(
        business=conversation.business,
        conversation=conversation,
        reason=reason,
        priority=priority or PRIORITY_BY_REASON.get(reason, "normal"),
    )
    conversation.status = "waiting_human"
    conversation.save(update_fields=["status", "updated_at"])
    ticket_id = ticket.id
    transaction.on_commit(lambda: _notify_escalation(ticket_id))
    return ticket


def _notify_escalation(ticket_id: int):
    from .tasks import notify_escalation_task

    notify_escalation_task.delay(ticket_id)
