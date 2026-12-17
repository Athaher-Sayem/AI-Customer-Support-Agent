import json

import httpx
import pytest
from pydantic import BaseModel

from apps.common.llm import (
    LLMClient,
    LLMNotConfiguredError,
    LLMOutputError,
    LLMRequestError,
    ToolCall,
    check_llm_connection,
    get_llm_client,
)


class Answer(BaseModel):
    answer: str
    confidence: float


def make_client(handler, **kwargs):
    options = {
        "base_url": "https://llm.example/v1",
        "api_key": "test-key",
        "model": "demo-model",
        "transport": httpx.MockTransport(handler),
    }
    options.update(kwargs)
    return LLMClient(**options)


def completion(content=None, tool_calls=None, usage=None):
    message = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    return httpx.Response(200, json={"choices": [{"message": message}], "usage": usage or {}})


def test_chat_posts_openai_compatible_request_and_parses_content():
    seen = []

    def handler(request):
        seen.append(request)
        return completion("Hello", usage={"total_tokens": 5})

    client = make_client(handler, session_id="conv-123")
    resp = client.chat([{"role": "user", "content": "hi"}])
    assert resp.content == "Hello"
    assert resp.usage == {"total_tokens": 5}
    req = seen[0]
    assert str(req.url) == "https://llm.example/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer test-key"
    assert req.headers["x-opencode-session"] == "conv-123"
    body = json.loads(req.content)
    assert body["model"] == "demo-model"
    assert body["messages"] == [{"role": "user", "content": "hi"}]
    assert "tools" not in body


def test_tool_calls_parsed_into_toolcall_objects():
    seen = []

    def handler(request):
        seen.append(request)
        return completion(
            None,
            tool_calls=[
                {
                    "id": "call_9",
                    "type": "function",
                    "function": {"name": "search_products", "arguments": '{"query": "panjabi"}'},
                }
            ],
        )

    tools = [
        {
            "name": "search_products",
            "description": "d",
            "parameters": {"type": "object", "properties": {}},
        }
    ]
    client = make_client(handler)
    resp = client.chat([{"role": "user", "content": "hi"}], tools=tools)
    assert resp.tool_calls == [
        ToolCall(id="call_9", name="search_products", arguments={"query": "panjabi"})
    ]
    assert resp.content is None
    body = json.loads(seen[0].content)
    assert body["tools"][0]["type"] == "function"
    assert body["tools"][0]["function"]["name"] == "search_products"


def test_json_schema_valid_first_call_returns_parsed():
    seen = []

    def handler(request):
        seen.append(request)
        return completion(json.dumps({"answer": "ok", "confidence": 0.9}))

    client = make_client(handler)
    resp = client.chat([{"role": "user", "content": "hi"}], json_schema=Answer)
    assert resp.parsed == Answer(answer="ok", confidence=0.9)
    assert len(seen) == 1
    body = json.loads(seen[0].content)
    assert body["messages"][0]["role"] == "system"
    assert "schema" in body["messages"][0]["content"].lower()


def test_json_schema_invalid_retries_once_then_succeeds():
    seen = []
    responses = [
        completion("not json at all"),
        completion(json.dumps({"answer": "fine", "confidence": 0.8})),
    ]

    def handler(request):
        seen.append(request)
        return responses.pop(0)

    client = make_client(handler)
    resp = client.chat([{"role": "user", "content": "hi"}], json_schema=Answer)
    assert resp.parsed == Answer(answer="fine", confidence=0.8)
    assert len(seen) == 2
    second_body = json.loads(seen[1].content)
    assert second_body["messages"][-2]["role"] == "assistant"
    assert second_body["messages"][-1]["role"] == "user"
    assert "not valid JSON" in second_body["messages"][-1]["content"]


def test_json_schema_invalid_twice_raises_llm_output_error():
    seen = []

    def handler(request):
        seen.append(request)
        return completion("still not json")

    client = make_client(handler)
    with pytest.raises(LLMOutputError):
        client.chat([{"role": "user", "content": "hi"}], json_schema=Answer)
    assert len(seen) == 2


def test_blank_api_key_raises_not_configured():
    client = LLMClient(base_url="https://llm.example/v1", api_key="", model="m")
    with pytest.raises(LLMNotConfiguredError):
        client.chat([{"role": "user", "content": "hi"}])


def test_http_error_raises_llm_request_error_without_leaking_key():
    def handler(request):
        return httpx.Response(500, json={"error": {"message": "boom"}})

    client = make_client(handler)
    with pytest.raises(LLMRequestError) as exc_info:
        client.chat([{"role": "user", "content": "hi"}])
    assert exc_info.value.status_code == 500
    assert "boom" in str(exc_info.value)
    assert "test-key" not in str(exc_info.value)


def test_stream_chat_yields_deltas():
    seen = []
    sse = (
        'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"lo"}}]}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request):
        seen.append(request)
        return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})

    client = make_client(handler)
    chunks = list(client.stream_chat([{"role": "user", "content": "hi"}]))
    assert chunks == ["Hel", "lo"]
    body = json.loads(seen[0].content)
    assert body["stream"] is True


def test_session_header_always_sent_when_no_session_id_given():
    seen = []

    def handler(request):
        seen.append(request)
        return completion("Hi")

    client = make_client(handler)
    client.chat([{"role": "user", "content": "hi"}])
    assert seen[0].headers["x-opencode-session"].startswith("asc-")


def test_get_llm_client_uses_settings(settings):
    settings.LLM_BASE_URL = "https://x.example/v1"
    settings.LLM_API_KEY = "k"
    settings.LLM_MODEL = "m"
    client = get_llm_client(session_id="s1")
    assert client.base_url == "https://x.example/v1"
    assert client.api_key == "k"
    assert client.model == "m"
    assert client.session_id == "s1"


def test_llm_smoke_helper_reports_model_list_and_reply():
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json={"data": [{"id": "m2"}, {"id": "m1"}]})
        return completion("ok", usage={"total_tokens": 3})

    transport = httpx.MockTransport(handler)
    client = make_client(handler, model="m1")
    result = check_llm_connection(client, transport=transport)
    assert result["models_checked"] is True
    assert result["model_available"] is True
    assert result["available_models"] == ["m1", "m2"]
    assert result["reply"] == "ok"
    missing = check_llm_connection(make_client(handler, model="nope"), transport=transport)
    assert missing["model_available"] is False
