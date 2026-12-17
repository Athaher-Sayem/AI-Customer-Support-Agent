import re

from apps.tickets.escalation import escalate, matches_human_request, should_escalate
from apps.tickets.services import record_unanswered

from . import rag
from .language import detect_script_language
from .messages import canned
from .models import Message
from .rag import RAGResult, _reply_language

UNANSWERED_LOG_REASONS = {"unanswerable", "low_confidence", "repeated_failure"}
BANGLISH_HINT = re.compile(
    r"\b(amar|apnar|apni|kotha|kothay|bolbo|bolun|manush|manusher|shathe|chai|din|hobe|koto)\b",
    re.IGNORECASE,
)


def build_history(conversation, limit: int = 12) -> list[dict]:
    latest = list(conversation.messages.order_by("-created_at", "-id")[:limit])
    latest.reverse()
    role_map = {
        "customer": "user",
        "bot": "assistant",
        "agent": "assistant",
        "system": "system",
    }
    history = []
    for message in latest:
        mapped = role_map.get(message.role)
        if mapped and message.content:
            history.append({"role": mapped, "content": message.content})
    return history


def _save_bot_message(conversation, result: RAGResult) -> Message:
    return Message.objects.create(
        conversation=conversation,
        role="bot",
        content=result.reply,
        language=result.language,
        sources=result.sources,
        confidence=result.confidence,
        answerable=result.answerable,
        needs_human=result.needs_human,
        ui=result.ui,
    )


def send_message(conversation, text: str) -> tuple[Message | None, RAGResult]:
    """Save the customer message, run RAG + escalation, save and return the bot message + result."""
    history = build_history(conversation)
    script_language = detect_script_language(text)
    customer_message = Message.objects.create(
        conversation=conversation,
        role="customer",
        content=text,
        language=script_language,
    )

    if conversation.is_test:
        result = rag.answer_question(conversation, text, history=history)
        return _save_bot_message(conversation, result), result

    if conversation.status in ("waiting_human", "with_human"):
        open_ticket = (
            conversation.tickets.filter(status__in=["open", "assigned"]).order_by("id").first()
        )
        result = RAGResult(
            reply="",
            language=script_language,
            sources=[],
            confidence=0.0,
            needs_human=True,
            answerable=None,
            ticket_id=open_ticket.id if open_ticket else None,
        )
        return None, result

    if conversation.status == "closed":
        conversation.status = "bot"
        conversation.save(update_fields=["status", "updated_at"])

    if matches_human_request(text):
        ticket = escalate(conversation, "human_requested", "high")
        language = "bn" if script_language == "bn" or BANGLISH_HINT.search(text or "") else "en"
        reply = canned("HUMAN_HANDOFF_REPLY", language)
        bot_message = Message.objects.create(
            conversation=conversation,
            role="bot",
            content=reply,
            language=language,
            sources=[],
            confidence=0.0,
            answerable=False,
            needs_human=True,
            ui=[],
            meta={"ticket_id": ticket.id, "reason": "human_requested"},
        )
        result = RAGResult(
            reply=reply,
            language=language,
            sources=[],
            confidence=0.0,
            needs_human=True,
            answerable=False,
            ticket_id=ticket.id,
            tool_flags={"human_requested"},
        )
        return bot_message, result

    result = rag.answer_question(conversation, text, history=history)
    escalation = should_escalate(conversation, text, result)
    if escalation is not None:
        reason, priority = escalation
        ticket = escalate(conversation, reason, priority)
        language = _reply_language(result.language, script_language)
        if reason == "verification_lockout":
            canned_key = "LOCKOUT_REPLY"
        elif getattr(result, "llm_unavailable", False):
            canned_key = "LLM_UNAVAILABLE_REPLY"
        else:
            canned_key = "ESCALATION_REPLY"
        reply = canned(canned_key, language)
        bot_message = Message.objects.create(
            conversation=conversation,
            role="bot",
            content=reply,
            language=language,
            sources=[],
            confidence=result.confidence,
            answerable=False,
            needs_human=True,
            ui=[],
            meta={"ticket_id": ticket.id, "reason": reason},
        )
        if reason in UNANSWERED_LOG_REASONS:
            record_unanswered(
                conversation.business,
                text,
                language=script_language,
                source_message=customer_message,
            )
        result.reply = reply
        result.language = language
        result.sources = []
        result.needs_human = True
        result.answerable = False
        result.ticket_id = ticket.id
        result.ui = []
        return bot_message, result

    return _save_bot_message(conversation, result), result
