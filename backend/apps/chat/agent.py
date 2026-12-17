import json

from django.conf import settings

from apps.knowledge.retrieval import hybrid_search

from .connectors.noop import NoopConnector
from .connectors.registry import get_connector
from .language import detect_script_language
from .messages import canned
from .prompts import agent_system_prompt
from .rag import (
    LLMNotConfiguredError,
    LLMOutputError,
    LLMRequestError,
    RAGResult,
    _escalation,
    _parse_answer,
    _reply_language,
    _resolve_sources,
    llm_module,
)
from .schemas import AgentAnswer
from .tools import TOOL_SCHEMAS, ToolContext, execute_tool


def _merge_ui(existing: list[dict], new_blocks: list[dict]) -> list[dict]:
    result = list(existing)
    for block in new_blocks:
        block_type = block.get("type")
        if block_type == "order_card":
            result = [
                item
                for item in result
                if not (
                    item.get("type") == "order_card"
                    and item.get("order_ref") == block.get("order_ref")
                )
            ]
            result.append(block)
        elif block_type == "product_cards":
            merged: dict[str, dict] = {}
            for item in result:
                if item.get("type") == "product_cards":
                    for product in item.get("items", []):
                        merged[product.get("ref")] = product
            for product in block.get("items", []):
                merged[product.get("ref")] = product
            result = [item for item in result if item.get("type") != "product_cards"]
            if merged:
                result.append({"type": "product_cards", "items": list(merged.values())[:5]})
        else:
            result.append(block)
    return result


def _finalize_answer(
    answer: AgentAnswer,
    chunks,
    detected_language: str,
    *,
    ui: list[dict],
    tool_flags: set[str],
    used_tool: bool,
    tool_mode: str,
) -> RAGResult:
    confidence = float(answer.confidence)
    if (
        not answer.answerable
        or confidence < float(settings.RAG_MIN_CONFIDENCE)
        or "connector_error" in tool_flags
    ):
        return _escalation(
            detected_language,
            answer_language=answer.language,
            confidence=confidence,
            ui=ui,
            tool_flags=tool_flags,
            used_tool=used_tool,
            tool_mode_used=tool_mode,
        )
    return RAGResult(
        reply=answer.answer,
        language=answer.language,
        sources=_resolve_sources(chunks, answer),
        confidence=confidence,
        needs_human=False,
        answerable=True,
        ui=ui,
        tool_flags=tool_flags,
        used_tool=used_tool,
        tool_mode_used=tool_mode,
    )


def _answer_without_tools(conversation, text, messages, chunks, detected_language):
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
    return _finalize_answer(
        answer,
        chunks,
        detected_language,
        ui=[],
        tool_flags=set(),
        used_tool=False,
        tool_mode="native",
    )


def answer_question(conversation, text: str, *, history: list[dict] | None = None) -> RAGResult:
    detected = detect_script_language(text)
    chunks = hybrid_search(conversation.business, text)
    connector = get_connector(conversation.business)
    tools_enabled = not isinstance(connector, NoopConnector)
    if not chunks and not tools_enabled:
        return _escalation(detected, canned_key="UNANSWERABLE_REPLY")

    messages: list[dict] = [
        {
            "role": "system",
            "content": agent_system_prompt(
                chunks,
                business_name=getattr(conversation.business, "name", ""),
                tools_enabled=tools_enabled,
            ),
        }
    ]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": text})

    if not tools_enabled:
        return _answer_without_tools(conversation, text, messages, chunks, detected)

    llm = llm_module.get_llm_client(session_id=f"conv-{conversation.public_id}")
    ui: list[dict] = []
    tool_flags: set[str] = set()
    used_tool = False
    max_rounds = int(settings.LLM_MAX_TOOL_ITERATIONS)
    rounds = 0
    answer: AgentAnswer | None = None
    try:
        while True:
            if rounds >= max_rounds:
                response = llm.chat(messages, tools=None)
                if response.tool_calls:
                    return _escalation(
                        detected,
                        tool_flags=tool_flags,
                        used_tool=used_tool,
                    )
            else:
                response = llm.chat(messages, tools=TOOL_SCHEMAS)
                if response.tool_calls:
                    rounds += 1
                    used_tool = True
                    messages.append(
                        {
                            "role": "assistant",
                            "content": response.content or "",
                            "tool_calls": [
                                {
                                    "id": call.id,
                                    "type": "function",
                                    "function": {
                                        "name": call.name,
                                        "arguments": json.dumps(call.arguments, ensure_ascii=False),
                                    },
                                }
                                for call in response.tool_calls
                            ],
                        }
                    )
                    ctx = ToolContext(conversation=conversation, connector=connector)
                    for call in response.tool_calls:
                        result = execute_tool(call.name, call.arguments, ctx)
                        tool_flags |= result.flags
                        ui = _merge_ui(ui, result.ui)
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.id,
                                "name": call.name,
                                "content": json.dumps(result.content, ensure_ascii=False),
                            }
                        )
                    if "lockout" in tool_flags:
                        language = _reply_language(None, detected)
                        return RAGResult(
                            reply=canned("LOCKOUT_REPLY", language),
                            language=language,
                            sources=[],
                            confidence=0.0,
                            needs_human=True,
                            answerable=False,
                            ui=[],
                            tool_flags=set(tool_flags),
                            used_tool=True,
                        )
                    continue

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
                retry_response = llm.chat(retry_messages, tools=None)
                answer = _parse_answer(retry_response)
                if answer is None:
                    return _escalation(
                        detected,
                        model_output_invalid=True,
                        tool_flags=tool_flags,
                        used_tool=used_tool,
                    )
            break
    except LLMOutputError:
        return _escalation(
            detected,
            model_output_invalid=True,
            tool_flags=tool_flags,
            used_tool=used_tool,
        )
    except (LLMNotConfiguredError, LLMRequestError):
        return _escalation(
            detected,
            canned_key="LLM_UNAVAILABLE_REPLY",
            tool_flags=tool_flags,
            used_tool=used_tool,
        )
    return _finalize_answer(
        answer,
        chunks,
        detected,
        ui=ui,
        tool_flags=tool_flags,
        used_tool=used_tool,
        tool_mode="native",
    )
