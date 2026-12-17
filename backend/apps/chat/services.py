from .language import detect_script_language
from .models import Message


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


def send_message(conversation, text: str) -> tuple[Message, object]:
    """Save the customer message, run the RAG engine, save and return the bot message + result."""
    from . import rag

    history = build_history(conversation)
    script_language = detect_script_language(text)
    Message.objects.create(
        conversation=conversation,
        role="customer",
        content=text,
        language=script_language,
    )
    result = rag.answer_question(conversation, text, history=history)
    bot_message = Message.objects.create(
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
    return bot_message, result
