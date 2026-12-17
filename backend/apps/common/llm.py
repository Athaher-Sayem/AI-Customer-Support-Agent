import json
import uuid
from dataclasses import dataclass, field
from typing import Iterator

import httpx
from django.conf import settings
from pydantic import BaseModel, ValidationError


class LLMError(Exception):
    pass


class LLMNotConfiguredError(LLMError):
    pass


class LLMRequestError(LLMError):
    def __init__(self, status_code: int, message: str = ""):
        self.status_code = status_code
        self.message = message
        super().__init__(f"LLM request failed ({status_code}): {message}")


class LLMOutputError(LLMError):
    def __init__(self, errors: str):
        self.errors = errors
        super().__init__(f"Model output failed validation: {errors}")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMResponse:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)
    parsed: BaseModel | None = None


def _schema_instruction(json_schema: type[BaseModel]) -> str:
    schema_text = json.dumps(json_schema.model_json_schema(), ensure_ascii=False)
    return (
        "Return ONLY a JSON object that matches this JSON schema "
        f"(no markdown, no extra text): {schema_text}"
    )


class LLMClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
        session_id: str | None = None,
    ):
        self.base_url = (base_url if base_url is not None else settings.LLM_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.LLM_API_KEY
        self.model = model if model is not None else settings.LLM_MODEL
        self.timeout = timeout if timeout is not None else settings.LLM_TIMEOUT_SECONDS
        self.transport = transport
        # OpenCode Go rejects chat requests without this routing header; always send a stable id.
        self.session_id = session_id or f"asc-{uuid.uuid4().hex}"

    def _headers(self) -> dict:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "x-opencode-session": self.session_id,
        }
        return headers

    def _require_key(self):
        if not self.api_key:
            raise LLMNotConfiguredError("LLM_API_KEY is not configured")

    def _post_chat(self, body: dict) -> dict:
        self._require_key()
        try:
            with httpx.Client(transport=self.transport, timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions", headers=self._headers(), json=body
                )
        except httpx.HTTPError as exc:
            raise LLMRequestError(0, str(exc)) from exc
        if response.status_code >= 400:
            try:
                payload = response.json()
                detail = (payload.get("error") or {}).get("message") or response.text[:300]
            except (ValueError, AttributeError):
                detail = response.text[:300]
            raise LLMRequestError(response.status_code, str(detail))
        return response.json()

    @staticmethod
    def _parse_chat_response(data: dict) -> LLMResponse:
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        content = message.get("content")
        calls: list[ToolCall] = []
        for raw_call in message.get("tool_calls") or []:
            function = raw_call.get("function") or {}
            raw_args = function.get("arguments")
            if isinstance(raw_args, dict):
                args = raw_args
            else:
                try:
                    args = json.loads(raw_args or "{}")
                except (TypeError, ValueError):
                    args = {}
                if not isinstance(args, dict):
                    args = {}
            calls.append(
                ToolCall(
                    id=str(raw_call.get("id") or ""),
                    name=str(function.get("name") or ""),
                    arguments=args,
                )
            )
        return LLMResponse(
            content=content,
            tool_calls=calls,
            raw=data,
            usage=data.get("usage") or {},
        )

    @staticmethod
    def _with_schema_instruction(messages: list[dict], json_schema: type[BaseModel]) -> list[dict]:
        instruction = {"role": "system", "content": _schema_instruction(json_schema)}
        copied = [dict(m) for m in messages]
        if copied and copied[0].get("role") == "system":
            return [copied[0], instruction, *copied[1:]]
        return [instruction, *copied]

    @staticmethod
    def _tools_payload(tools: list[dict] | None):
        if not tools:
            return None
        return [{"type": "function", "function": spec} for spec in tools]

    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        json_schema: type[BaseModel] | None = None,
    ) -> LLMResponse:
        request_messages = (
            self._with_schema_instruction(messages, json_schema)
            if json_schema is not None
            else [dict(m) for m in messages]
        )
        body: dict = {"model": self.model, "messages": request_messages}
        tools_payload = self._tools_payload(tools)
        if tools_payload:
            body["tools"] = tools_payload

        response = self._parse_chat_response(self._post_chat(body))
        if json_schema is None or response.tool_calls:
            return response

        try:
            response.parsed = json_schema.model_validate_json(response.content or "")
            return response
        except ValidationError as first_error:
            first_errors = str(first_error)

        retry_messages = [
            *request_messages,
            {"role": "assistant", "content": response.content or ""},
            {
                "role": "user",
                "content": (
                    "Your previous reply was not valid JSON for the required schema. "
                    f"Errors: {first_errors}. Return ONLY a valid JSON object."
                ),
            },
        ]
        retry_body = {**body, "messages": retry_messages}
        if tools_payload:
            retry_body["tools"] = tools_payload
        retry_response = self._parse_chat_response(self._post_chat(retry_body))
        if retry_response.tool_calls:
            return retry_response
        try:
            retry_response.parsed = json_schema.model_validate_json(retry_response.content or "")
        except ValidationError as second_error:
            raise LLMOutputError(str(second_error)) from second_error
        return retry_response

    def stream_chat(self, messages: list[dict], tools: list[dict] | None = None) -> Iterator[str]:
        self._require_key()
        body: dict = {"model": self.model, "messages": [dict(m) for m in messages], "stream": True}
        tools_payload = self._tools_payload(tools)
        if tools_payload:
            body["tools"] = tools_payload
        try:
            with httpx.Client(transport=self.transport, timeout=self.timeout) as client:
                with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=body,
                ) as response:
                    if response.status_code >= 400:
                        response.read()
                        raise LLMRequestError(response.status_code, response.text[:300])
                    for line in response.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            payload = json.loads(data_str)
                        except ValueError:
                            continue
                        delta = ((payload.get("choices") or [{}])[0].get("delta") or {}).get(
                            "content"
                        )
                        if delta:
                            yield delta
        except httpx.HTTPError as exc:
            raise LLMRequestError(0, str(exc)) from exc


def get_llm_client(session_id: str | None = None) -> LLMClient:
    return LLMClient(session_id=session_id)


def check_llm_connection(
    client: LLMClient | None = None, *, transport: httpx.BaseTransport | None = None
) -> dict:
    """Live smoke check helper: verify the provider model list and do one small chat round-trip."""
    client = client or get_llm_client()
    available: list[str] = []
    models_checked = False
    try:
        with httpx.Client(transport=transport, timeout=client.timeout) as http:
            response = http.get(
                settings.LLM_MODELS_URL,
                headers={"Authorization": f"Bearer {client.api_key}"},
            )
            if response.status_code == 200:
                payload = response.json()
                available = sorted(
                    str(item["id"]) for item in payload.get("data", []) if item.get("id")
                )
                models_checked = True
    except (httpx.HTTPError, ValueError, KeyError):
        models_checked = False

    model_available = (client.model in available) if models_checked else None
    response = client.chat(
        [{"role": "user", "content": "Reply with the single word: ok"}],
    )
    return {
        "model": client.model,
        "models_checked": models_checked,
        "model_available": model_available,
        "available_models": available,
        "reply": (response.content or "").strip(),
        "usage": response.usage,
    }
