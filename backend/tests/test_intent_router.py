import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.chat.agent import answer_question
from apps.chat.intent_router import RouterIntent
from apps.chat.messages import canned
from apps.chat.models import Conversation, ToolCallLog
from apps.chat.schemas import AgentAnswer
from apps.common.llm import LLMRequestError
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.orders.models import Order, OrderItem
from apps.orders.services import generate_order_number
from tests.conftest import llm_json, llm_response, make_user

pytestmark = pytest.mark.django_db


def vec(index):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


def router_json(intent, arguments=None, language="en"):
    return llm_response(
        json.dumps({"intent": intent, "arguments": arguments or {}, "language": language})
    )


@pytest.fixture
def env(business):
    business.is_demo_store = True
    business.save(update_fields=["is_demo_store"])
    category = Category.objects.create(name="Men", slug="men-router")
    brand = Brand.objects.create(name="Aarong", slug="aarong-router")
    product = Product.objects.create(
        category=category, brand=brand, name="Panjabi", name_bn="পাঞ্জাবি", slug="panjabi-router"
    )
    variant = ProductVariant.objects.create(
        product=product, size="M", color="White", sku="ROUTER-PAN-M", price=Decimal("1000"), stock=4
    )
    customer = make_user("buyer-router@example.com", "Buyer")
    order = Order.objects.create(
        order_number=generate_order_number(),
        user=customer,
        status="shipped",
        payment_status="cod_pending",
        courier_name="Pathao",
        tracking_number="PTH-2002",
        estimated_delivery=timezone.localdate() + timedelta(days=2),
        shipping_full_name="Buyer",
        shipping_phone="01712345678",
        shipping_email="buyer-router@example.com",
        shipping_division="Dhaka",
        shipping_district="Dhaka",
        shipping_details="House 1",
        subtotal=Decimal("1000.00"),
        total=Decimal("1000.00"),
    )
    OrderItem.objects.create(
        order=order,
        variant=variant,
        product_name=product.name,
        variant_label="M / White",
        sku=variant.sku,
        quantity=1,
        unit_price=Decimal("1000.00"),
        line_total=Decimal("1000.00"),
    )
    conversation = Conversation.objects.create(business=business, language="en")
    return {"conversation": conversation, "order": order}


@override_settings(LLM_TOOL_MODE="router")
def test_router_mode_executes_order_tool_and_returns_card(env, fake_embeddings, fake_llm):
    conversation = env["conversation"]
    order_ref = env["order"].order_number
    fake = fake_llm(
        [
            router_json("get_order_status", {"order_ref": order_ref, "phone_last4": "5678"}),
            llm_json(answer="Shipped via Pathao.", confidence=0.95, language="en"),
        ]
    )
    result = answer_question(conversation, f"Where is {order_ref}?", history=[])
    assert result.reply == "Shipped via Pathao."
    assert result.used_tool is True
    assert result.tool_mode_used == "router"
    assert result.ui[0]["type"] == "order_card"
    assert result.ui[0]["order_ref"] == order_ref
    assert fake.calls[0]["json_schema"] is RouterIntent
    assert fake.calls[1]["json_schema"] is AgentAnswer
    assert ToolCallLog.objects.filter(conversation=conversation).count() == 1
    conversation.refresh_from_db()
    assert conversation.verified_order_refs == [order_ref]


@override_settings(LLM_TOOL_MODE="router")
def test_router_human_intent_returns_escalation_reply(env, fake_embeddings, fake_llm):
    conversation = env["conversation"]
    fake = fake_llm([router_json("human")])
    result = answer_question(conversation, "I want to talk to a human", history=[])
    assert result.needs_human is True and result.answerable is False
    assert result.reply == canned("HUMAN_HANDOFF_REPLY", "en")
    assert len(fake.calls) == 1


@override_settings(LLM_TOOL_MODE="router")
def test_router_invalid_intent_falls_back_to_docs_answer(env, fake_embeddings, fake_llm):
    conversation = env["conversation"]
    source = KnowledgeSource.objects.create(
        business=conversation.business, kind="upload", name="Docs"
    )
    document = Document.objects.create(
        business=conversation.business,
        source=source,
        title="Return Policy",
        file="knowledge/2026/12/return.pdf",
        file_type="pdf",
    )
    chunk = Chunk.objects.create(
        business=conversation.business,
        source=source,
        document=document,
        text="Return policy allows returns within 7 days.",
        language="en",
        embedding=vec(0),
        source_title="Return Policy",
        page=1,
    )
    query = "What is the return policy?"
    fake_embeddings.set(query, vec(0))
    fake = fake_llm(
        [
            llm_response(json.dumps({"intent": "not_a_real_intent", "arguments": {}})),
            llm_json(
                answer="Within 7 days.",
                confidence=0.9,
                language="en",
                source_chunk_ids=[chunk.id],
            ),
        ]
    )
    result = answer_question(conversation, query, history=[])
    assert result.reply == "Within 7 days."
    assert result.used_tool is False
    assert result.tool_mode_used == "router"
    assert [s["chunk_id"] for s in result.sources] == [chunk.id]
    assert len(fake.calls) == 2


def test_native_400_tools_unsupported_falls_back_to_router(env, fake_embeddings, fake_llm):
    conversation = env["conversation"]
    order_ref = env["order"].order_number
    fake = fake_llm(
        [
            LLMRequestError(400, "tools are not supported by this model"),
            router_json("get_order_status", {"order_ref": order_ref, "phone_last4": "5678"}),
            llm_json(answer="Shipped via Pathao.", confidence=0.95, language="en"),
        ]
    )
    result = answer_question(conversation, f"Where is {order_ref}?", history=[])
    assert result.reply == "Shipped via Pathao."
    assert result.used_tool is True
    assert result.tool_mode_used == "router"
    assert result.ui[0]["type"] == "order_card"
    assert len(fake.calls) == 3
