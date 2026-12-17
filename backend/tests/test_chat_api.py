import pytest
from rest_framework.test import APIClient

from apps.chat.messages import canned
from apps.chat.models import Conversation, Message
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.tenants.models import WidgetKey
from tests.conftest import llm_json

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


@pytest.fixture
def widget_key(business):
    return WidgetKey.objects.get(business=business)


@pytest.fixture
def other_widget_key(other_business):
    return WidgetKey.objects.get(business=other_business)


@pytest.fixture
def kb(business):
    source = KnowledgeSource.objects.create(business=business, kind="upload", name="Docs")
    document = Document.objects.create(
        business=business,
        source=source,
        title="Return Policy",
        file="knowledge/2026/12/return.pdf",
        file_type="pdf",
    )
    chunk = Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text="Return policy allows returns within 7 days of delivery.",
        language="en",
        embedding=vec(0),
        source_title="Return Policy",
        page=3,
    )
    return {"source": source, "document": document, "chunk": chunk}


def public_client():
    return APIClient()


def create_session(client, widget_key, **body):
    return client.post(
        "/api/v1/chat/sessions/",
        body,
        format="json",
        HTTP_X_WIDGET_KEY=widget_key.public_key,
    )


def headers(widget_key, token):
    return {"HTTP_X_WIDGET_KEY": widget_key.public_key, "HTTP_X_SESSION_TOKEN": token}


def send(client, widget_key, token, session_id, text):
    return client.post(
        f"/api/v1/chat/sessions/{session_id}/messages/",
        {"text": text},
        format="json",
        **headers(widget_key, token),
    )


def poll(client, widget_key, token, session_id, after=None):
    url = f"/api/v1/chat/sessions/{session_id}/messages/"
    if after is not None:
        url += f"?after={after}"
    return client.get(url, **headers(widget_key, token))


def test_create_session_returns_token_greeting_and_hash_only_stored(business, widget_key):
    business.widget_greeting_bn = "স্বাগতম! কীভাবে সাহায্য করতে পারি?"
    business.save(update_fields=["widget_greeting_bn"])
    client = public_client()
    response = create_session(client, widget_key, locale="bn", page_url="https://shop.example/cart")
    assert response.status_code == 201, response.content
    body = response.json()
    assert set(body) == {"id", "session_token", "greeting", "language"}
    assert body["language"] == "bn"
    assert body["greeting"] == "স্বাগতম! কীভাবে সাহায্য করতে পারি?"
    assert body["session_token"] and len(body["session_token"]) >= 32
    conversation = Conversation.objects.get(public_id=body["id"])
    assert conversation.business_id == business.id
    assert conversation.session_token_hash != body["session_token"]
    assert len(conversation.session_token_hash) == 64
    assert conversation.language == "bn"
    assert conversation.visitor_meta["page_url"] == "https://shop.example/cart"
    assert conversation.visitor_meta["locale"] == "bn"


def test_send_message_returns_reply_json_and_persists_messages(
    business, widget_key, kb, fake_embeddings, fake_llm
):
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="You can return within 7 days.",
                language="en",
                confidence=0.91,
                source_chunk_ids=[kb["chunk"].id],
            )
        ]
    )
    client = public_client()
    session = create_session(client, widget_key, locale="en").json()
    response = send(client, widget_key, session["session_token"], session["id"], query)
    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == {
        "reply",
        "language",
        "sources",
        "confidence",
        "needs_human",
        "ticket_id",
        "message_id",
        "ui",
    }
    assert body["reply"] == "You can return within 7 days."
    assert body["language"] == "en"
    assert body["confidence"] == pytest.approx(0.91)
    assert body["needs_human"] is False
    assert body["ticket_id"] is None
    assert body["ui"] == []
    assert body["sources"][0]["chunk_id"] == kb["chunk"].id
    assert body["sources"][0]["document_title"] == "Return Policy"
    conversation = Conversation.objects.get(public_id=session["id"])
    messages = list(conversation.messages.all())
    assert [m.role for m in messages] == ["customer", "bot"]
    assert messages[0].content == query
    assert messages[1].pk == body["message_id"]
    assert messages[1].sources == body["sources"]
    assert messages[1].confidence == pytest.approx(0.91)
    assert messages[1].answerable is True


def test_poll_after_returns_only_newer_messages(
    business, widget_key, kb, fake_embeddings, fake_llm
):
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[kb["chunk"].id],
            ),
            llm_json(
                answer="Within seven days of delivery.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[kb["chunk"].id],
            ),
        ]
    )
    client = public_client()
    session = create_session(client, widget_key).json()
    first = send(client, widget_key, session["session_token"], session["id"], query).json()
    second = send(client, widget_key, session["session_token"], session["id"], query).json()
    after_first = poll(
        client, widget_key, session["session_token"], session["id"], after=first["message_id"]
    )
    assert after_first.status_code == 200
    body = after_first.json()
    assert body["conversation_status"] == "bot"
    assert [m["role"] for m in body["messages"]] == ["customer", "bot"]
    assert body["messages"][1]["id"] == second["message_id"]
    assert all(m["id"] > first["message_id"] for m in body["messages"])
    everything = poll(client, widget_key, session["session_token"], session["id"]).json()
    assert [m["role"] for m in everything["messages"]] == ["customer", "bot", "customer", "bot"]
    message_fields = set(everything["messages"][1])
    assert {
        "id",
        "role",
        "content",
        "language",
        "created_at",
        "sources",
        "confidence",
        "needs_human",
        "ui",
        "feedback",
        "sender_name",
    } <= message_fields


def test_wrong_session_token_403(business, widget_key):
    client = public_client()
    session = create_session(client, widget_key).json()
    bad_send = send(client, widget_key, "wrong-token", session["id"], "hello")
    assert bad_send.status_code == 403
    bad_poll = poll(client, widget_key, "wrong-token", session["id"])
    assert bad_poll.status_code == 403
    assert Message.objects.count() == 0


def test_other_business_widget_key_gets_404_on_session(
    business, other_business, widget_key, other_widget_key
):
    client = public_client()
    session = create_session(client, widget_key).json()
    bad_send = send(client, other_widget_key, session["session_token"], session["id"], "hello")
    assert bad_send.status_code == 404
    bad_poll = poll(client, other_widget_key, session["session_token"], session["id"])
    assert bad_poll.status_code == 404
    assert Conversation.objects.filter(business=other_business).count() == 0


def test_unknown_widget_key_403(business, widget_key):
    client = public_client()
    missing = client.post("/api/v1/chat/sessions/", {}, format="json")
    assert missing.status_code == 403
    unknown = client.post(
        "/api/v1/chat/sessions/", {}, format="json", HTTP_X_WIDGET_KEY="wk_unknown"
    )
    assert unknown.status_code == 403


def test_empty_or_too_long_text_400(business, widget_key):
    client = public_client()
    session = create_session(client, widget_key).json()
    for payload in [{}, {"text": ""}, {"text": "   "}, {"text": "a" * 4001}]:
        r = client.post(
            f"/api/v1/chat/sessions/{session['id']}/messages/",
            payload,
            format="json",
            **headers(widget_key, session["session_token"]),
        )
        assert r.status_code == 400, payload
    assert Message.objects.count() == 0


def test_business_a_retrieval_never_returns_b_answers(
    business, other_business, widget_key, fake_embeddings, fake_llm
):
    other_source = KnowledgeSource.objects.create(
        business=other_business, kind="upload", name="Docs"
    )
    other_doc = Document.objects.create(
        business=other_business,
        source=other_source,
        title="Other Policy",
        file="knowledge/other.pdf",
        file_type="pdf",
    )
    Chunk.objects.create(
        business=other_business,
        source=other_source,
        document=other_doc,
        text="Return policy allows returns within 7 days of delivery.",
        language="en",
        embedding=vec(0),
        source_title="Other Policy",
        page=1,
    )
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm([])
    client = public_client()
    session = create_session(client, widget_key).json()
    response = send(client, widget_key, session["session_token"], session["id"], query)
    assert response.status_code == 200
    body = response.json()
    assert fake.calls == []
    assert body["needs_human"] is True
    assert body["sources"] == []
    assert body["reply"] == canned("UNANSWERABLE_REPLY", "en")
