import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.chat.messages import canned
from apps.chat.models import Conversation, Message
from apps.chat.services import send_message
from apps.common.llm import LLMNotConfiguredError
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.tenants.models import WidgetKey
from apps.tickets.models import Ticket, UnansweredQuestion
from tests.conftest import llm_json

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


def make_doc_chunk(business):
    source = KnowledgeSource.objects.create(business=business, kind="upload", name="Docs")
    document = Document.objects.create(
        business=business,
        source=source,
        title="Return Policy",
        file="knowledge/2026/12/return.pdf",
        file_type="pdf",
    )
    return Chunk.objects.create(
        business=business,
        source=source,
        document=document,
        text="Return policy allows returns within 7 days.",
        language="en",
        embedding=vec(0),
        source_title="Return Policy",
        page=2,
    )


def widget_headers(key):
    return {"HTTP_X_WIDGET_KEY": key.public_key}


@pytest.fixture
def chunk(business):
    return make_doc_chunk(business)


def create_session(client, key, locale="en"):
    r = client.post(
        "/api/v1/chat/sessions/", {"locale": locale}, format="json", **widget_headers(key)
    )
    assert r.status_code == 201
    return r.json()


def send_api(client, key, session, text):
    return client.post(
        f"/api/v1/chat/sessions/{session['id']}/messages/",
        {"text": text},
        format="json",
        HTTP_X_WIDGET_KEY=key.public_key,
        HTTP_X_SESSION_TOKEN=session["session_token"],
    )


def test_unanswerable_creates_ticket_email_unanswered_and_reply_ticket_id(
    business, fake_embeddings, fake_llm, django_capture_on_commit_callbacks
):
    key = WidgetKey.objects.get(business=business)
    fake = fake_llm([])
    client = APIClient()
    session = create_session(client, key)
    with django_capture_on_commit_callbacks(execute=True):
        response = send_api(client, key, session, "Do you offer drone delivery on Mars?")
    assert response.status_code == 200
    body = response.json()
    ticket = Ticket.objects.get()
    assert body["ticket_id"] == ticket.id
    assert body["needs_human"] is True
    assert body["sources"] == []
    assert body["reply"] == canned("ESCALATION_REPLY", "en")
    assert ticket.reason == "unanswerable" and ticket.priority == "normal"
    conversation = Conversation.objects.get(public_id=session["id"])
    assert conversation.status == "waiting_human"
    assert (
        UnansweredQuestion.objects.get(business=business).question
        == "Do you offer drone delivery on Mars?"
    )
    assert len(mail.outbox) == 1
    assert fake.calls == []


@pytest.mark.parametrize(
    "text,expected_lang",
    [
        ("I want to talk to a human", "en"),
        ("মানুষের সাথে কথা বলতে চাই", "bn"),
        ("manush er shathe kotha bolbo", "bn"),
    ],
)
def test_human_request_escalates_without_calling_llm(
    business, fake_embeddings, fake_llm, text, expected_lang, django_capture_on_commit_callbacks
):
    key = WidgetKey.objects.get(business=business)
    fake = fake_llm([])
    client = APIClient()
    session = create_session(client, key)
    with django_capture_on_commit_callbacks(execute=True):
        body = send_api(client, key, session, text).json()
    assert fake.calls == []
    ticket = Ticket.objects.get()
    assert ticket.reason == "human_requested" and ticket.priority == "high"
    assert body["ticket_id"] == ticket.id
    assert body["needs_human"] is True
    assert body["reply"] == canned("HUMAN_HANDOFF_REPLY", expected_lang)
    assert len(mail.outbox) == 1


def test_negative_sentiment_and_sensitive_topic_escalate(
    business, chunk, fake_embeddings, fake_llm
):
    conversation = Conversation.objects.create(business=business)
    fake_embeddings.set("What is the return policy?", vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                confidence=0.9,
                language="en",
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    bot, result = send_message(
        conversation, "This is the worst service, completely useless and terrible!!!"
    )
    assert (
        result.ticket_id
        and Ticket.objects.filter(reason="negative_sentiment", priority="high").exists()
    )
    assert bot.needs_human is True
    assert bot.meta["reason"] == "negative_sentiment"

    conversation2 = Conversation.objects.create(business=business, status="bot")
    fake_embeddings.set("What is the return policy?", vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                confidence=0.9,
                language="en",
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    bot2, result2 = send_message(conversation2, "I want a refund now")
    assert (
        result2.ticket_id
        and Ticket.objects.filter(reason="sensitive_topic", priority="high").exists()
    )


def test_repeated_failure_escalates_high(business, fake_embeddings, fake_llm):
    conversation = Conversation.objects.create(business=business)
    Message.objects.create(
        conversation=conversation,
        role="bot",
        content="Sorry 1",
        answerable=False,
        needs_human=False,
    )
    Message.objects.create(
        conversation=conversation,
        role="bot",
        content="Sorry 2",
        answerable=False,
        needs_human=False,
    )
    fake = fake_llm([])
    bot, result = send_message(conversation, "Unclear question with no docs")
    ticket = Ticket.objects.get()
    assert ticket.reason == "repeated_failure" and ticket.priority == "high"
    assert result.ticket_id == ticket.id and fake.calls == []
    assert UnansweredQuestion.objects.filter(business=business).count() == 1


def test_verification_lockout_escalation_reply_is_lockout_message(
    business, fake_embeddings, fake_llm
):
    conversation = Conversation.objects.create(business=business, failed_attempts=5, language="bn")
    fake = fake_llm([])
    bot, result = send_message(conversation, "hello")
    assert result.ticket_id == Ticket.objects.get().id
    assert bot.content == canned("LOCKOUT_REPLY", "en")
    assert result.needs_human is True and result.sources == []
    assert fake.calls == []


def test_customer_messages_do_not_call_llm_while_ticket_open(
    business, fake_embeddings, fake_llm, django_capture_on_commit_callbacks
):
    key = WidgetKey.objects.get(business=business)
    fake = fake_llm([])
    client = APIClient()
    session = create_session(client, key)
    with django_capture_on_commit_callbacks(execute=True):
        first = send_api(client, key, session, "Do you offer drone delivery?").json()
    assert first["ticket_id"]
    ticket = Ticket.objects.get()
    conversation = Conversation.objects.get(public_id=session["id"])
    assert conversation.status == "waiting_human"
    response = send_api(client, key, session, "Hello? Anyone there?")
    assert response.status_code == 200
    body = response.json()
    assert body["needs_human"] is True
    assert body["ticket_id"] == ticket.id
    assert body["message_id"] is None
    assert fake.calls == []
    roles = list(Message.objects.filter(conversation=conversation).values_list("role", flat=True))
    assert roles.count("bot") == 1  # no new bot message while waiting for a human


def test_agent_resolve_returns_conversation_to_bot_and_llm_answers_again(
    business, chunk, fake_embeddings, fake_llm
):
    conversation = Conversation.objects.create(business=business, status="with_human")
    ticket = Ticket.objects.create(business=business, conversation=conversation, status="resolved")
    ticket.resolved_at = timezone.now()
    ticket.save(update_fields=["resolved_at"])
    conversation.status = "bot"
    conversation.save(update_fields=["status"])
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                confidence=0.9,
                language="en",
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    bot, result = send_message(conversation, query)
    assert result.needs_human is False and result.ticket_id is None
    assert bot.sources and bot.content == "Within 7 days."


def test_test_chat_conversation_has_no_ticket_email_or_unanswered_row(
    business, fake_embeddings, fake_llm, django_capture_on_commit_callbacks
):
    conversation = Conversation.objects.create(business=business, is_test=True)
    fake_llm([])
    bot, result = send_message(conversation, "Random unanswerable question")
    assert result.needs_human is True
    assert Ticket.objects.count() == 0
    assert UnansweredQuestion.objects.count() == 0
    assert len(mail.outbox) == 0
    assert bot.needs_human is True


def test_llm_unavailable_provider_error_escalates(
    business, chunk, fake_embeddings, fake_llm, django_capture_on_commit_callbacks
):
    fake_embeddings.set("What is the return policy?", vec(0))
    fake_llm([LLMNotConfiguredError("no key")])
    conversation = Conversation.objects.create(business=business)
    with django_capture_on_commit_callbacks(execute=True):
        bot, result = send_message(conversation, "What is the return policy?")
    assert result.ticket_id == Ticket.objects.get().id
    assert bot.content == canned("LLM_UNAVAILABLE_REPLY", "en")
    assert result.needs_human is True
