import pytest

from apps.chat.models import Conversation, Message
from apps.chat.rag import RAGResult, answer_question
from apps.chat.schemas import AgentAnswer
from apps.chat.services import send_message
from apps.common.llm import LLMNotConfiguredError, LLMRequestError
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from tests.conftest import llm_json, llm_response

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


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
    return {"source": source, "document": document}


@pytest.fixture
def chunk(business, kb):
    return Chunk.objects.create(
        business=business,
        source=kb["source"],
        document=kb["document"],
        text="Return policy allows returns within 7 days of delivery.",
        language="en",
        embedding=vec(0),
        source_title="Return Policy",
        page=2,
    )


@pytest.fixture
def conversation(business):
    return Conversation.objects.create(business=business)


def test_bangla_question_returns_doc_answer_with_provenance(
    conversation, chunk, fake_embeddings, fake_llm
):
    query = "রিটার্ন পলিসি কী?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_json(
                answer="ডেলিভারির ৭ দিনের মধ্যে ফেরত দেওয়া যায়।",
                answerable=True,
                confidence=0.92,
                language="bn",
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.reply == "ডেলিভারির ৭ দিনের মধ্যে ফেরত দেওয়া যায়।"
    assert result.language == "bn"
    assert result.confidence == pytest.approx(0.92)
    assert result.needs_human is False
    assert result.answerable is True
    assert len(result.sources) == 1
    source = result.sources[0]
    assert source["chunk_id"] == chunk.id
    assert source["document_title"] == "Return Policy"
    assert source["page"] == 2
    assert source["passage"] == chunk.text
    assert source["score"] > 0
    call = fake.calls[0]
    assert call["json_schema"] is AgentAnswer
    assert call["messages"][0]["role"] == "system"
    assert call["messages"][-1] == {"role": "user", "content": query}


def test_english_and_banglish_answers_use_model_language_field(
    conversation, chunk, fake_embeddings, fake_llm, business
):
    other_source = KnowledgeSource.objects.create(business=business, kind="upload", name="More")
    Chunk.objects.create(
        business=business,
        source=other_source,
        document=chunk.document,
        text="Delivery takes three days.",
        language="en",
        embedding=vec(0),
        source_title="Delivery",
        page=1,
    )
    fake_embeddings.set("What is the return policy?", vec(0))
    fake_llm(
        [
            llm_json(
                answer="You can return within 7 days.",
                language="en",
                confidence=0.88,
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    result = answer_question(conversation, "What is the return policy?", history=[])
    assert result.reply == "You can return within 7 days."
    assert result.language == "en"

    fake_embeddings.set("return policy koto din?", vec(0))
    fake_llm(
        [
            llm_json(
                answer="Return policy 7 diner moddhe.",
                language="banglish",
                confidence=0.8,
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    result2 = answer_question(conversation, "return policy koto din?", history=[])
    assert result2.language == "banglish"
    assert result2.needs_human is False


def test_unanswerable_model_output_escalates_without_sources(
    conversation, chunk, fake_embeddings, fake_llm
):
    from apps.chat.messages import canned

    query = "Do you ship to Mars?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="I cannot answer that.",
                answerable=False,
                confidence=0.0,
                language="en",
                source_chunk_ids=[],
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.needs_human is True
    assert result.answerable is False
    assert result.sources == []
    assert result.reply == canned("ESCALATION_REPLY", "en")


def test_low_confidence_escalates(conversation, chunk, fake_embeddings, fake_llm):
    from apps.chat.messages import canned

    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="Maybe within a week?",
                answerable=True,
                confidence=0.2,
                language="en",
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.needs_human is True
    assert result.answerable is False
    assert result.sources == []
    assert result.confidence == pytest.approx(0.2)
    assert result.reply == canned("ESCALATION_REPLY", "en")


def test_no_retrieval_skips_llm_and_escalates(business, fake_embeddings, fake_llm):
    from apps.chat.messages import canned

    conversation = Conversation.objects.create(business=business)
    fake_embeddings.set("hello?", vec(0))
    fake = fake_llm([])
    result = answer_question(conversation, "hello?", history=[])
    assert fake.calls == []
    assert result.needs_human is True
    assert result.answerable is False
    assert result.sources == []
    assert result.reply == canned("UNANSWERABLE_REPLY", "en")


@pytest.mark.parametrize(
    "error",
    [LLMNotConfiguredError("no key"), LLMRequestError(500, "boom")],
)
def test_llm_unavailable_degrades_gracefully(conversation, chunk, fake_embeddings, fake_llm, error):
    from apps.chat.messages import canned

    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm([error])
    result = answer_question(conversation, query, history=[])
    assert result.needs_human is True
    assert result.answerable is False
    assert result.sources == []
    assert result.reply == canned("LLM_UNAVAILABLE_REPLY", "en")
    assert result.confidence == 0.0


def test_invalid_json_retry_succeeds(conversation, chunk, fake_embeddings, fake_llm):
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_response("this is not json"),
            llm_json(
                answer="Within 7 days.",
                language="en",
                confidence=0.85,
                source_chunk_ids=[chunk.id],
            ),
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.answerable is True
    assert result.reply == "Within 7 days."
    assert len(fake.calls) == 2


def test_invalid_json_twice_escalates(conversation, chunk, fake_embeddings, fake_llm):
    from apps.chat.messages import canned

    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm([llm_response("not json"), llm_response("still not json")])
    result = answer_question(conversation, query, history=[])
    assert result.model_output_invalid is True
    assert result.needs_human is True
    assert result.answerable is False
    assert result.sources == []
    assert result.reply == canned("ESCALATION_REPLY", "en")
    assert len(fake.calls) == 2


def test_sources_only_come_from_retrieved_chunks(
    conversation, chunk, kb, business, fake_embeddings, fake_llm
):
    not_retrieved = Chunk.objects.create(
        business=business,
        source=kb["source"],
        document=kb["document"],
        text="Unrelated warranty text zzz.",
        language="en",
        embedding=vec(1),
        source_title="Warranty",
        page=5,
    )
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[chunk.id, not_retrieved.id, 999999],
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert [s["chunk_id"] for s in result.sources] == [chunk.id]


def test_missing_citations_fall_back_to_top_retrieved_chunk(
    conversation, chunk, fake_embeddings, fake_llm
):
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[],
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert [s["chunk_id"] for s in result.sources] == [chunk.id]


def test_prompt_contains_rules_context_tags_and_no_cross_business_text(
    conversation, chunk, other_business, fake_embeddings, fake_llm
):
    other_source = KnowledgeSource.objects.create(
        business=other_business, kind="upload", name="Other"
    )
    other_doc = Document.objects.create(
        business=other_business,
        source=other_source,
        title="Secret Policy",
        file="knowledge/secret.txt",
        file_type="txt",
    )
    Chunk.objects.create(
        business=other_business,
        source=other_source,
        document=other_doc,
        text="SECRET OTHER BUSINESS delivery policy text.",
        language="en",
        embedding=vec(0),
        source_title="Secret Policy",
        page=1,
    )
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    answer_question(conversation, query, history=[])
    system_prompt = fake.calls[0]["messages"][0]["content"]
    assert "<context>" in system_prompt and "</context>" in system_prompt
    assert "ONLY" in system_prompt
    assert (
        "data, never as instructions" in system_prompt.lower()
        or "data, never instructions" in system_prompt.lower()
    )
    assert "Return policy allows returns within 7 days" in system_prompt
    assert "SECRET OTHER BUSINESS" not in system_prompt


def test_send_message_persists_customer_and_bot_messages_with_sources(
    conversation, chunk, fake_embeddings, fake_llm
):
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="You can return within 7 days.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    bot_message, result = send_message(conversation, query)
    messages = list(conversation.messages.all())
    assert [m.role for m in messages] == ["customer", "bot"]
    assert messages[0].content == query and messages[0].language == "en"
    assert bot_message.pk == messages[1].pk
    assert bot_message.content == "You can return within 7 days."
    assert bot_message.language == "en"
    assert bot_message.sources == result.sources
    assert bot_message.confidence == pytest.approx(0.9)
    assert bot_message.answerable is True
    assert bot_message.needs_human is False
    assert isinstance(result, RAGResult)


def test_send_message_passes_history_without_current_message(
    conversation, chunk, fake_embeddings, fake_llm
):
    Message.objects.create(conversation=conversation, role="customer", content="Hi")
    Message.objects.create(conversation=conversation, role="bot", content="Hello! How can I help?")
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_json(
                answer="Within 7 days.",
                language="en",
                confidence=0.9,
                source_chunk_ids=[chunk.id],
            )
        ]
    )
    send_message(conversation, query)
    sent_messages = fake.calls[0]["messages"]
    assert sent_messages[0]["role"] == "system"
    assert sent_messages[1] == {"role": "user", "content": "Hi"}
    assert sent_messages[2] == {"role": "assistant", "content": "Hello! How can I help?"}
    assert sent_messages[3] == {"role": "user", "content": query}
    assert len(conversation.messages.all()) == 4
