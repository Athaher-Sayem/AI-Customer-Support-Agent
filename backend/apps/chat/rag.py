from dataclasses import dataclass, field

from django.conf import settings

from apps.common import llm as llm_module
from apps.common.llm import (
    LLMNotConfiguredError,
    LLMOutputError,
    LLMRequestError,
)
from apps.knowledge.retrieval import RetrievedChunk, hybrid_search

from .language import detect_script_language
from .messages import canned
from .prompts import rag_system_prompt
from .schemas import AgentAnswer


@dataclass
class RAGResult:
    reply: str
    language: str
    sources: list[dict]
    confidence: float
    needs_human: bool
    answerable: bool | None
    ui: list[dict] = field(default_factory=list)
    model_output_invalid: bool = False


def _reply_language(answer_language: str | None, detected_language: str) -> str:
    if answer_language in ("bn", "banglish") or detected_language == "bn":
        return "bn"
    return "en"


def _source_dict(chunk: RetrievedChunk) -> dict:
    return {
        "chunk_id": chunk.chunk_id,
        "document_title": chunk.document_title,
        "page": chunk.page,
        "passage": chunk.text,
        "score": round(float(chunk.rrf_score), 6),
    }


def _parse_answer(response) -> AgentAnswer | None:
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, AgentAnswer):
        return parsed
    try:
        return AgentAnswer.model_validate_json(response.content or "")
    except Exception:  # noqa: BLE001 - invalid JSON or validation error
        return None


def _escalation(
    detected_language: str,
    *,
    answer_language: str | None = None,
    canned_key: str = "ESCALATION_REPLY",
    model_output_invalid: bool = False,
    confidence: float = 0.0,
) -> RAGResult:
    language = _reply_language(answer_language, detected_language)
    return RAGResult(
        reply=canned(canned_key, language),
        language=language,
        sources=[],
        confidence=confidence,
        needs_human=True,
        answerable=False,
        model_output_invalid=model_output_invalid,
    )


def answer_question(conversation, text: str, *, history: list[dict] | None = None) -> RAGResult:
    detected_language = detect_script_language(text)
    chunks = hybrid_search(conversation.business, text)
    if not chunks:
        return _escalation(detected_language, canned_key="UNANSWERABLE_REPLY")

    messages: list[dict] = [
        {
            "role": "system",
            "content": rag_system_prompt(
                chunks, business_name=getattr(conversation.business, "name", "")
            ),
        }
    ]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": text})

    llm = llm_module.get_llm_client(session_id=f"conv-{conversation.public_id}")
    try:
        response = llm.chat(messages, json_schema=AgentAnswer)
        answer = _parse_answer(response)
        if answer is None:
            retry_messages = [
                *messages,
                {"role": "assistant", "content": response.content or ""},
                {
                    "role": "user",
                    "content": (
                        "Your previous reply was not valid JSON for the required schema. "
                        "Return ONLY a valid JSON object."
                    ),
                },
            ]
            response = llm.chat(retry_messages, json_schema=AgentAnswer)
            answer = _parse_answer(response)
        if answer is None:
            return _escalation(detected_language, model_output_invalid=True)
    except LLMOutputError:
        return _escalation(detected_language, model_output_invalid=True)
    except (LLMNotConfiguredError, LLMRequestError):
        return _escalation(detected_language, canned_key="LLM_UNAVAILABLE_REPLY")

    confidence = float(answer.confidence)
    if not answer.answerable or confidence < float(settings.RAG_MIN_CONFIDENCE):
        return _escalation(
            detected_language,
            answer_language=answer.language,
            confidence=confidence,
        )

    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    sources: list[dict] = []
    seen: set[int] = set()
    for chunk_id in answer.source_chunk_ids:
        chunk = by_id.get(chunk_id)
        if chunk is not None and chunk_id not in seen:
            seen.add(chunk_id)
            sources.append(_source_dict(chunk))
    if not sources:
        sources.append(_source_dict(chunks[0]))
    return RAGResult(
        reply=answer.answer,
        language=answer.language,
        sources=sources,
        confidence=confidence,
        needs_human=False,
        answerable=True,
    )
