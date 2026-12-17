import hashlib
import json
import math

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


class FakeEmbedder:
    def __init__(self, default_dim=None):
        from django.conf import settings as django_settings

        self.dim = int(default_dim or django_settings.EMBEDDING_DIM)
        self.explicit: dict[str, list[float]] = {}

    def set(self, text, vector):
        self.explicit[text] = list(vector)

    def set_group(self, texts, vector):
        for text in texts:
            self.explicit[text] = list(vector)

    def _hash_vector(self, text):
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw = [((digest[i % len(digest)] / 255.0) * 2 - 1) for i in range(self.dim)]
        norm = math.sqrt(sum(value * value for value in raw)) or 1.0
        return [value / norm for value in raw]

    def _vector(self, text):
        if text in self.explicit:
            return list(self.explicit[text])
        return self._hash_vector(text)

    def embed_texts(self, texts):
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        return self._vector(text)


@pytest.fixture
def fake_embeddings(monkeypatch):
    embedder = FakeEmbedder()
    monkeypatch.setattr("apps.common.embeddings.get_embedding_client", lambda: embedder)
    return embedder


PASSWORD = "V7t!qR2mZx9#"


def make_user(email="user@example.com", full_name="User"):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.create_user(email=email, password=PASSWORD, full_name=full_name)


def make_business_client(user, business, **extra_headers):
    client = APIClient()
    client.force_authenticate(user=user)
    client.defaults["HTTP_X_BUSINESS_ID"] = str(business.id)
    for key, value in extra_headers.items():
        client.defaults[key] = value
    return client


@pytest.fixture
def business(db):
    from apps.tenants.models import Business, WidgetKey

    business = Business.objects.create(
        name="Demo Shop", slug="demo-shop", escalation_email="support@example.com"
    )
    WidgetKey.objects.create(business=business, name="Default")
    return business


@pytest.fixture
def other_business(db):
    from apps.tenants.models import Business, WidgetKey

    business = Business.objects.create(name="Other Shop", slug="other-shop")
    WidgetKey.objects.create(business=business, name="Default")
    return business


@pytest.fixture
def owner_user(db):
    return make_user("owner@example.com", "Owner")


@pytest.fixture
def owner_membership(db, owner_user, business):
    from apps.tenants.models import BusinessMember

    return BusinessMember.objects.create(business=business, user=owner_user, role="owner")


@pytest.fixture
def owner_client(owner_user, owner_membership, business):
    return make_business_client(owner_user, business)


@pytest.fixture
def agent_user(db):
    return make_user("agent@example.com", "Agent")


@pytest.fixture
def agent_client(agent_user, business):
    from apps.tenants.models import BusinessMember

    BusinessMember.objects.create(business=business, user=agent_user, role="agent")
    return make_business_client(agent_user, business)
