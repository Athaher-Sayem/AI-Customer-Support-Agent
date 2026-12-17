import pytest
from django.core import mail
from django.test import override_settings

import apps.common.embeddings as embeddings_module
from apps.chat.models import Conversation, Message
from apps.chat.rag import RAGResult, answer_question
from apps.common.llm import LLMNotConfiguredError
from apps.knowledge.faq import faq_chunk_text
from apps.knowledge.models import FAQEntry
from apps.knowledge.retrieval import hybrid_search
from apps.tickets.escalation import escalate, matches_human_request, should_escalate
from apps.tickets.models import Ticket, UnansweredQuestion
from apps.tickets.services import (
    AlreadyAnswered,
    ignore_unanswered,
    promote_unanswered,
    record_unanswered,
)
from tests.conftest import llm_json

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


def make_result(
    answerable=True, confidence=0.9, needs_human=False, model_output_invalid=False, tool_flags=None
):
    return RAGResult(
        reply="reply",
        language="en",
        sources=[],
        confidence=confidence,
        needs_human=needs_human,
        answerable=answerable,
        model_output_invalid=model_output_invalid,
        tool_flags=set(tool_flags or set()),
    )


@pytest.fixture
def conversation(business):
    return Conversation.objects.create(business=business)


@pytest.mark.parametrize(
    "text",
    [
        "I want to talk to a human",
        "please connect me to an agent",
        "Can I speak to a real person?",
        "মানুষের সাথে কথা বলতে চাই",
        "manush er shathe kotha bolbo",
    ],
)
def test_human_request_patterns_en_bn_banglish(text):
    assert matches_human_request(text) is True


def test_normal_text_is_not_human_request():
    assert matches_human_request("What is the return policy?") is False


@pytest.mark.parametrize(
    "text,expected_reason,expected_priority",
    [
        ("I want a refund for my order", "sensitive_topic", "high"),
        ("payment failed twice and I was charged twice", "sensitive_topic", "high"),
        ("রিফান্ড চাই", "sensitive_topic", "high"),
        (
            "This is the worst service, completely useless and terrible!!!",
            "negative_sentiment",
            "high",
        ),
    ],
)
def test_sensitive_and_negative_triggers(conversation, text, expected_reason, expected_priority):
    reason, priority = should_escalate(conversation, text, make_result())
    assert (reason, priority) == (expected_reason, expected_priority)


def test_normal_answer_returns_none(conversation):
    assert should_escalate(conversation, "Where is the shop?", make_result()) is None


def test_lockout_trigger_from_failed_attempts_or_flag(conversation):
    conversation.failed_attempts = 5
    conversation.save(update_fields=["failed_attempts"])
    assert should_escalate(conversation, "hi", make_result()) == ("verification_lockout", "high")
    conversation.failed_attempts = 0
    conversation.save(update_fields=["failed_attempts"])
    result = make_result(tool_flags={"lockout"})
    assert should_escalate(conversation, "hi", result) == ("verification_lockout", "high")


def test_unanswerable_low_confidence_and_invalid_output_triggers(conversation):
    assert should_escalate(conversation, "q", make_result(answerable=False)) == (
        "unanswerable",
        "normal",
    )
    assert should_escalate(conversation, "q", make_result(confidence=0.2)) == (
        "low_confidence",
        "normal",
    )
    assert should_escalate(conversation, "q", make_result(model_output_invalid=True)) == (
        "invalid_model_output",
        "normal",
    )


def test_repeated_failure_trigger_with_two_prior_failed_messages(conversation):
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
    result = make_result(answerable=False)
    assert should_escalate(conversation, "q", result) == ("repeated_failure", "high")
    # Messages that already escalated do not count as non-escalated failures.
    Message.objects.all().delete()
    Message.objects.create(
        conversation=conversation,
        role="bot",
        content="Escalated",
        answerable=False,
        needs_human=True,
    )
    Message.objects.create(
        conversation=conversation,
        role="bot",
        content="Escalated 2",
        answerable=False,
        needs_human=True,
    )
    assert should_escalate(conversation, "q", result) == ("unanswerable", "normal")


def test_escalate_creates_one_ticket_sets_waiting_and_emails_admins(
    conversation, business, owner_membership, django_capture_on_commit_callbacks
):
    from apps.tenants.models import BusinessMember
    from tests.conftest import make_user

    agent = make_user("agent-esc@example.com", "Agent")
    BusinessMember.objects.create(business=business, user=agent, role="agent")
    Message.objects.create(
        conversation=conversation, role="customer", content="Where is my refund? " * 20
    )
    with django_capture_on_commit_callbacks(execute=True):
        ticket = escalate(conversation, "unanswerable", "normal")
        second = escalate(conversation, "unanswerable", "normal")
    assert second.pk == ticket.pk
    assert Ticket.objects.count() == 1
    assert ticket.status == "open" and ticket.priority == "normal"
    conversation.refresh_from_db()
    assert conversation.status == "waiting_human"
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert set(sent.to) == {"support@example.com", "owner@example.com", "agent-esc@example.com"}
    assert f"#{ticket.id}" in sent.subject
    assert "Unanswerable" in sent.subject or "unanswerable" in sent.subject.lower()
    assert "Where is my refund?" in sent.body
    assert "http://localhost:5173" in sent.body
    assert len(sent.body) < 4000


def test_escalation_email_truncates_last_message(conversation, django_capture_on_commit_callbacks):
    Message.objects.create(conversation=conversation, role="customer", content="x" * 2000)
    with django_capture_on_commit_callbacks(execute=True):
        escalate(conversation, "human_requested", "high")
    assert "x" * 501 not in mail.outbox[0].body


def test_record_unanswered_clusters_five_paraphrases_into_one_row(business, fake_embeddings):
    wordings = [
        "Do you deliver to Sylhet?",
        "Can you ship to Sylhet?",
        "Is delivery available in Sylhet?",
        "Sylhet e delivery hoy?",
        "Sylhet what is the delivery charge?",
    ]
    fake_embeddings.set_group(wordings, vec(0))
    rows = [record_unanswered(business, wording, language="en") for wording in wordings]
    assert UnansweredQuestion.objects.filter(business=business).count() == 1
    row = UnansweredQuestion.objects.get(business=business)
    assert row.count == 5
    assert row.question == wordings[0]
    assert row.variants == wordings[1:]
    assert row.cluster_id == rows[0].cluster_id
    assert row.first_seen <= row.last_seen


def test_unrelated_question_creates_second_cluster(business, fake_embeddings):
    fake_embeddings.set("Do you deliver to Sylhet?", vec(0))
    fake_embeddings.set("Do you sell laptops?", vec(1))
    first = record_unanswered(business, "Do you deliver to Sylhet?")
    second = record_unanswered(business, "Do you sell laptops?")
    assert first.pk != second.pk
    assert first.cluster_id != second.cluster_id
    assert UnansweredQuestion.objects.filter(business=business).count() == 2


def test_clusters_never_cross_business(business, other_business, fake_embeddings):
    fake_embeddings.set("Same question", vec(0))
    a = record_unanswered(business, "Same question")
    b = record_unanswered(other_business, "Same question")
    assert a.pk != b.pk
    assert a.count == 1 and b.count == 1


def test_record_unanswered_without_embedding_still_creates_row(business, monkeypatch):
    def failing_embed_query(text):
        raise LLMNotConfiguredError("no key")

    monkeypatch.setattr(
        embeddings_module,
        "get_embedding_client",
        lambda: type("E", (), {"embed_query": staticmethod(failing_embed_query)})(),
    )
    row = record_unanswered(business, "Question without embedding")
    assert row.pk and row.embedding is None and row.count == 1


def test_promote_creates_faq_embedded_chunk_and_marks_answered(business, fake_embeddings):
    row = record_unanswered(business, "Do you deliver nationwide?", language="en")
    faq = promote_unanswered(
        row,
        answer_en="Yes we deliver nationwide in 3 days.",
        answer_bn="হ্যাঁ সারা দেশে ৩ দিনে ডেলিভারি দিই।",
    )
    row.refresh_from_db()
    assert row.status == "answered" and row.resolved_faq_id == faq.id
    assert faq.business_id == business.id and faq.source.kind == "faq"
    assert faq.question_en == "Do you deliver nationwide?"
    chunk = faq.chunks.get()
    assert chunk.business_id == business.id and chunk.faq_id == faq.id
    assert len(chunk.embedding) == 1024
    assert "Yes we deliver nationwide" in chunk.text
    with pytest.raises(AlreadyAnswered):
        promote_unanswered(row, answer_en="Again")


def test_promote_bangla_question_puts_text_in_question_bn(business, fake_embeddings):
    row = record_unanswered(business, "ডেলিভারি চার্জ কত?", language="bn")
    faq = promote_unanswered(row, answer_bn="ঢাকার ভেতরে ৬০ টাকা।")
    assert faq.question_bn == "ডেলিভারি চার্জ কত?" and faq.question_en == ""
    assert faq.answer_bn == "ঢাকার ভেতরে ৬০ টাকা।"


def test_ignore_unanswered(business, fake_embeddings):
    row = record_unanswered(business, "Ignore me?")
    ignore_unanswered(row)
    row.refresh_from_db()
    assert row.status == "ignored"


def test_promoted_faq_is_retrieved_and_citable_next_time(business, fake_embeddings, fake_llm):
    row = record_unanswered(business, "Do you deliver nationwide?", language="en")
    faq = promote_unanswered(row, answer_en="Yes we deliver nationwide in 3 days.")
    chunk = faq.chunks.get()
    query = "Do you deliver nationwide?"
    fake_embeddings.set(query, chunk.embedding)
    hits = hybrid_search(business, query)
    assert hits and hits[0].chunk_id == chunk.id
    conversation = Conversation.objects.create(business=business)
    fake_llm(
        [
            llm_json(
                answer="Yes, we deliver nationwide in 3 days.",
                confidence=0.95,
                language="en",
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.answerable is True
    assert result.sources[0]["chunk_id"] == chunk.id
    assert result.sources[0]["document_title"].startswith("FAQ:")


@override_settings()
def test_dashboard_url_setting_present(settings):
    assert settings.DASHBOARD_URL
    assert faq_chunk_text(FAQEntry(question_en="Q?", answer_en="A.")) == "Q: Q?\nA: A."
