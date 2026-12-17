import json

import pytest
from rest_framework.test import APIClient

from apps.common.llm import LLMResponse, ToolCall


@pytest.fixture
def api_client():
    return APIClient()


class FakeLLMClient:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def chat(self, messages, tools=None, json_schema=None):
        self.calls.append(
            {
                "messages": [dict(m) for m in messages],
                "tools": tools,
                "json_schema": json_schema,
            }
        )
        if not self.responses:
            raise AssertionError("FakeLLMClient has no queued responses")
        item = self.responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def stream_chat(self, messages, tools=None):
        self.calls.append({"messages": messages, "tools": tools, "json_schema": None})
        while self.responses:
            item = self.responses.pop(0)
            if isinstance(item, BaseException):
                raise item
            if isinstance(item, str):
                yield item
            elif isinstance(item, LLMResponse) and item.content:
                yield item.content


def llm_response(content=None, tool_calls=None, usage=None):
    return LLMResponse(
        content=content, tool_calls=list(tool_calls or []), raw={}, usage=usage or {}
    )


def llm_tool_call(name, arguments=None, call_id="call_1"):
    return LLMResponse(
        content=None,
        tool_calls=[ToolCall(id=call_id, name=name, arguments=arguments or {})],
        raw={},
        usage={},
    )


def llm_json(
    answer="",
    answerable=True,
    confidence=0.9,
    language="en",
    source_chunk_ids=(),
    **extra,
):
    payload = {
        "answer": answer,
        "answerable": answerable,
        "confidence": confidence,
        "language": language,
        "source_chunk_ids": list(source_chunk_ids),
        **extra,
    }
    return llm_response(json.dumps(payload, ensure_ascii=False))


@pytest.fixture
def fake_llm(monkeypatch):
    def install(responses=None):
        fake = FakeLLMClient(responses)
        monkeypatch.setattr("apps.common.llm.get_llm_client", lambda session_id=None: fake)
        return fake

    return install
