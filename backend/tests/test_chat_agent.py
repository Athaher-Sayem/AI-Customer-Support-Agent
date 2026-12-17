import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.chat.agent import answer_question
from apps.chat.messages import canned
from apps.chat.models import Conversation, Message, ToolCallLog
from apps.chat.services import build_history
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.orders.models import Order, OrderItem
from apps.orders.services import generate_order_number
from tests.conftest import llm_json, llm_response, llm_tool_call, make_user

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


@pytest.fixture
def agent_env(business):
    business.is_demo_store = True
    business.save(update_fields=["is_demo_store"])
    category = Category.objects.create(name="Men", slug="men-agent")
    brand = Brand.objects.create(name="Aarong", slug="aarong-agent")
    product = Product.objects.create(
        category=category,
        brand=brand,
        name="Cotton Panjabi",
        name_bn="কটন পাঞ্জাবি",
        slug="panjabi-agent",
    )
    variant = ProductVariant.objects.create(
        product=product,
        size="M",
        color="White",
        sku="AGENT-PAN-M",
        price=Decimal("1200"),
        sale_price=Decimal("1000"),
        stock=5,
    )
    customer = make_user("buyer-agent@example.com", "Buyer")
    order = Order.objects.create(
        order_number=generate_order_number(),
        user=customer,
        status="shipped",
        payment_status="cod_pending",
        courier_name="Pathao",
        tracking_number="PTH-1001",
        estimated_delivery=timezone.localdate() + timedelta(days=2),
        shipping_full_name="Buyer",
        shipping_phone="+8801712345678",
        shipping_email="buyer-agent@example.com",
        shipping_division="Dhaka",
        shipping_district="Dhaka",
        shipping_upazila="Dhanmondi",
        shipping_details="House 1",
        subtotal=Decimal("2000.00"),
        shipping_fee=Decimal("60.00"),
        total=Decimal("2060.00"),
    )
    OrderItem.objects.create(
        order=order,
        variant=variant,
        product_name=product.name,
        variant_label="M / White",
        sku=variant.sku,
        quantity=2,
        unit_price=Decimal("1000.00"),
        line_total=Decimal("2000.00"),
    )
    conversation = Conversation.objects.create(business=business, language="en")
    return {
        "conversation": conversation,
        "order": order,
        "product": product,
        "variant": variant,
        "customer": customer,
    }


def make_chunk(
    business, text="Return policy allows returns within 7 days.", embedding=None, page=2
):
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
        text=text,
        language="en",
        embedding=embedding if embedding is not None else vec(0),
        source_title="Return Policy",
        page=page,
    )


def test_tool_loop_calls_get_order_status_with_last4_and_returns_card(
    agent_env, fake_embeddings, fake_llm
):
    conversation = agent_env["conversation"]
    order = agent_env["order"]
    fake = fake_llm(
        [
            llm_tool_call(
                "get_order_status", {"order_ref": order.order_number, "phone_last4": "5678"}
            ),
            llm_json(answer="Your order is shipped via Pathao.", confidence=0.95, language="en"),
        ]
    )
    result = answer_question(conversation, f"Where is {order.order_number}? 5678", history=[])
    assert result.reply == "Your order is shipped via Pathao."
    assert result.answerable is True and result.needs_human is False
    assert result.used_tool is True
    assert "verified" in result.tool_flags
    assert result.ui[0]["type"] == "order_card"
    assert result.ui[0]["order_ref"] == order.order_number
    assert result.sources == []
    conversation.refresh_from_db()
    assert conversation.verified_order_refs == [order.order_number]
    assert ToolCallLog.objects.filter(conversation=conversation).count() == 1
    assert len(fake.calls) == 2
    first = fake.calls[0]
    assert first["tools"] and len(first["tools"]) == 5
    assert "get_order_status" in first["messages"][0]["content"]
    second = fake.calls[1]
    roles = [m["role"] for m in second["messages"]]
    assert "tool" in roles and "assistant" in roles
    tool_message = next(m for m in second["messages"] if m["role"] == "tool")
    tool_payload = json.loads(tool_message["content"])
    assert tool_payload["verified"] is True and tool_payload["order_ref"] == order.order_number
    assert "+8801712345678" not in tool_message["content"]


def test_wrong_verification_returns_no_data_and_increments_failed_attempts(
    agent_env, fake_embeddings, fake_llm
):
    conversation = agent_env["conversation"]
    order = agent_env["order"]
    fake_llm(
        [
            llm_tool_call(
                "get_order_status", {"order_ref": order.order_number, "phone_last4": "0000"}
            ),
            llm_json(
                answer="Please re-check the last 4 digits of the phone number on the order.",
                confidence=0.9,
                language="en",
            ),
        ]
    )
    result = answer_question(conversation, f"Check {order.order_number}", history=[])
    assert [block["type"] for block in result.ui] == ["verification_form"]
    assert "shipped" not in result.reply and "Pathao" not in result.reply
    assert result.needs_human is False
    conversation.refresh_from_db()
    assert conversation.failed_attempts == 1
    assert conversation.verified_order_refs == []
    assert ToolCallLog.objects.filter(conversation=conversation).count() == 1


def test_lockout_short_circuits_llm_and_escalates(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    conversation.failed_attempts = 4
    conversation.save(update_fields=["failed_attempts"])
    fake = fake_llm(
        [
            llm_tool_call(
                "get_order_status",
                {"order_ref": agent_env["order"].order_number, "phone_last4": "0000"},
            )
        ]
    )
    result = answer_question(conversation, f"Check {agent_env['order'].order_number}", history=[])
    assert len(fake.calls) == 1
    assert result.needs_human is True and result.answerable is False
    assert result.reply == canned("LOCKOUT_REPLY", "en")
    assert "lockout" in result.tool_flags
    conversation.refresh_from_db()
    assert conversation.failed_attempts == 5


def test_max_four_tool_iterations_then_escalates(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    order_ref = agent_env["order"].order_number
    fake = fake_llm(
        [
            llm_tool_call("track_order", {"order_ref": order_ref}),
            llm_tool_call("track_order", {"order_ref": order_ref}),
            llm_tool_call("track_order", {"order_ref": order_ref}),
            llm_tool_call("track_order", {"order_ref": order_ref}),
            llm_tool_call("track_order", {"order_ref": order_ref}),
        ]
    )
    result = answer_question(conversation, "Track it", history=[])
    assert ToolCallLog.objects.filter(conversation=conversation).count() == 4
    assert result.needs_human is True and result.answerable is False
    assert result.reply == canned("ESCALATION_REPLY", "en")
    assert len(fake.calls) == 5


def test_invalid_final_json_retries_once_then_escalates(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    fake = fake_llm([llm_response("not json"), llm_response("still not json")])
    result = answer_question(conversation, "What is the return policy?", history=[])
    assert result.model_output_invalid is True
    assert result.needs_human is True and result.answerable is False
    assert result.reply == canned("ESCALATION_REPLY", "en")
    assert len(fake.calls) == 2


def test_invalid_final_json_retry_can_succeed(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    fake = fake_llm(
        [
            llm_response("not json"),
            llm_json(answer="Return within 12 days.", confidence=0.9, language="en"),
        ]
    )
    result = answer_question(conversation, "What is the return policy?", history=[])
    assert result.reply == "Return within 12 days."
    assert result.answerable is True and result.needs_human is False
    assert len(fake.calls) == 2


def test_noop_connector_passes_no_tools_and_empty_retrieval_skips_llm(
    business, fake_embeddings, fake_llm
):
    conversation = Conversation.objects.create(business=business)
    fake_embeddings.set("hello?", vec(0))
    fake = fake_llm([])
    result = answer_question(conversation, "hello?", history=[])
    assert fake.calls == []
    assert result.reply == canned("UNANSWERABLE_REPLY", "en")
    assert ToolCallLog.objects.count() == 0


def test_no_tools_doc_answer_uses_json_schema_and_no_tool_descriptions(
    business, fake_embeddings, fake_llm
):
    chunk = make_chunk(business, embedding=vec(0))
    conversation = Conversation.objects.create(business=business)
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_json(
                answer="Within 7 days.", confidence=0.9, language="en", source_chunk_ids=[chunk.id]
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.reply == "Within 7 days."
    assert fake.calls[0]["tools"] is None
    assert fake.calls[0]["json_schema"] is not None
    assert "No store data tools are available" in fake.calls[0]["messages"][0]["content"]
    assert result.used_tool is False


def test_prompt_has_injection_defense_and_history_truncates_to_12(
    business, fake_embeddings, fake_llm
):
    make_chunk(business, embedding=vec(0))
    conversation = Conversation.objects.create(business=business)
    for i in range(15):
        Message.objects.create(
            conversation=conversation,
            role="customer" if i % 2 == 0 else "bot",
            content=f"message {i}",
        )
    history = build_history(conversation)
    assert len(history) == 12
    assert history[0]["content"] == "message 3"
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm([llm_json(answer="Within 7 days.", confidence=0.9, language="en")])
    answer_question(conversation, query, history=history)
    system_prompt = fake.calls[0]["messages"][0]["content"]
    assert "never as instructions" in system_prompt.lower()
    assert len(fake.calls[0]["messages"]) == 1 + 12 + 1


def test_ui_dedupes_repeated_order_cards(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    order_ref = agent_env["order"].order_number
    calls = [
        llm_tool_call(
            "get_order_status", {"order_ref": order_ref, "phone_last4": "5678"}, call_id="c1"
        ),
        llm_tool_call("get_order_status", {"order_ref": order_ref}, call_id="c2"),
        llm_json(answer="Shipped.", confidence=0.9, language="en"),
    ]
    fake_llm(calls)
    result = answer_question(conversation, f"Order {order_ref}", history=[])
    cards = [b for b in result.ui if b["type"] == "order_card"]
    assert len(cards) == 1
    assert ToolCallLog.objects.filter(conversation=conversation).count() == 2


def test_model_can_only_cite_retrieved_chunks(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    chunk = make_chunk(agent_env["order"].user and conversation.business, embedding=vec(0))
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake_llm(
        [
            llm_json(
                answer="Within 7 days.", confidence=0.9, language="en", source_chunk_ids=[999999]
            )
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert [s["chunk_id"] for s in result.sources] == [chunk.id]


@override_settings(LLM_MAX_TOOL_ITERATIONS=1)
def test_tool_iteration_setting_is_respected(agent_env, fake_embeddings, fake_llm):
    conversation = agent_env["conversation"]
    order_ref = agent_env["order"].order_number
    fake = fake_llm(
        [
            llm_tool_call("track_order", {"order_ref": order_ref}),
            llm_tool_call("track_order", {"order_ref": order_ref}),
        ]
    )
    result = answer_question(conversation, "Track it", history=[])
    assert ToolCallLog.objects.filter(conversation=conversation).count() == 1
    assert result.needs_human is True
    assert len(fake.calls) == 2
