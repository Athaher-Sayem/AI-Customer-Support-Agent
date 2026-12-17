from dataclasses import dataclass, field

from django.conf import settings

from apps.common import llm as llm_module
from apps.common.llm import (
    LLMNotConfiguredError,
    LLMOutputError,
    LLMRequestError,
)
from apps.knowledge.retrieval import RetrievedChunk

from .language import detect_script_language
from .messages import canned
from .prompts import rag_system_prompt
from .schemas import AgentAnswer

__all__ = [
    "RAGResult",
    "answer_question",
    "rag_system_prompt",
    "detect_script_language",
    "llm_module",
    "LLMNotConfiguredError",
    "LLMOutputError",
    "LLMRequestError",
    "RetrievedChunk",
    "settings",
    "canned",
]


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
    tool_flags: set[str] = field(default_factory=set)
    used_tool: bool = False
    tool_mode_used: str = "native"
    ticket_id: int | None = None
    llm_unavailable: bool = False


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
    ui: list[dict] | None = None,
    tool_flags: set[str] | None = None,
    used_tool: bool = False,
    tool_mode_used: str = "native",
) -> RAGResult:
    language = _reply_language(answer_language, detected_language)
    return RAGResult(
        reply=canned(canned_key, language),
        language=language,
        sources=[],
        confidence=confidence,
        needs_human=True,
        answerable=False,
        ui=list(ui or []),
        model_output_invalid=model_output_invalid,
        tool_flags=set(tool_flags or set()),
        used_tool=used_tool,
        tool_mode_used=tool_mode_used,
        llm_unavailable=(canned_key == "LLM_UNAVAILABLE_REPLY"),
    )


def _resolve_sources(chunks: list[RetrievedChunk], answer: AgentAnswer) -> list[dict]:
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    sources: list[dict] = []
    seen: set[int] = set()
    for chunk_id in answer.source_chunk_ids:
        chunk = by_id.get(chunk_id)
        if chunk is not None and chunk_id not in seen:
            seen.add(chunk_id)
            sources.append(_source_dict(chunk))
    if not sources and chunks:
        sources.append(_source_dict(chunks[0]))
    return sources


def answer_question(conversation, text: str, *, history: list[dict] | None = None) -> RAGResult:
    from .agent import answer_question as implementation

    return implementation(conversation, text, history=history)
