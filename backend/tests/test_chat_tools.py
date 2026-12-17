import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.chat.connectors.demo_store import DemoStoreConnector
from apps.chat.models import Conversation, ToolCallLog
from apps.chat.order_status import build_order_card
from apps.chat.tools import ToolContext, execute_tool
from apps.orders.models import Order, OrderItem
from apps.orders.services import generate_order_number
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def order_env(business):
    business.is_demo_store = True
    business.save(update_fields=["is_demo_store"])
    category = Category.objects.create(name="Men", slug="men-tools")
    brand = Brand.objects.create(name="Aarong", slug="aarong-tools")
    product = Product.objects.create(
        category=category,
        brand=brand,
        name="Cotton Panjabi",
        name_bn="কটন পাঞ্জাবি",
        slug="panjabi-tools",
    )
    variant = ProductVariant.objects.create(
        product=product,
        size="M",
        color="White",
        sku="TOOL-PAN-M",
        price=Decimal("1200"),
        sale_price=Decimal("1000"),
        stock=5,
    )
    customer = make_user("buyer@example.com", "Buyer")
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
        shipping_email="buyer@example.com",
        shipping_division="Dhaka",
        shipping_district="Dhaka",
        shipping_upazila="Dhanmondi",
        shipping_details="House 1, Road 2",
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
    ctx = ToolContext(conversation=conversation, connector=DemoStoreConnector(business))
    return {
        "ctx": ctx,
        "conversation": conversation,
        "order": order,
        "product": product,
        "variant": variant,
        "customer": customer,
    }


def test_successful_verification_marks_conversation_and_returns_masked_card(order_env):
    ctx = order_env["ctx"]
    order = order_env["order"]
    result = execute_tool(
        "get_order_status",
        {"order_ref": order.order_number, "phone_last4": "5678"},
        ctx,
    )
    assert result.content["verified"] is True
    assert result.content["status"] == "shipped"
    assert result.content["total"] == "৳2,060"
    assert "verified" in result.flags
    assert result.flags.isdisjoint({"verification_failed", "lockout"})
    assert len(result.ui) == 1
    card = result.ui[0]
    assert card["type"] == "order_card"
    assert card["order_ref"] == order.order_number
    assert card["status"] == "shipped"
    assert card["status_label_bn"]
    assert len(card["steps"]) == 5
    assert [step["key"] for step in card["steps"]] == [
        "placed",
        "confirmed",
        "shipped",
        "out_for_delivery",
        "delivered",
    ]
    assert card["steps"][2]["done"] is True and card["steps"][3]["done"] is False
    assert card["courier"] == "Pathao" and card["tracking_number"] == "PTH-1001"
    assert card["terminal"] is False
    assert order_env["conversation"].verified_order_refs == [order.order_number]
    blob = json.dumps(result.content, ensure_ascii=False)
    assert "+8801712345678" not in blob and "01712345678" not in blob
    assert "buyer@example.com" not in blob
    assert "bu***@example.com" in blob
    assert "House 1" not in blob
    log = ToolCallLog.objects.get(conversation=order_env["conversation"])
    assert log.tool_name == "get_order_status"
    assert log.arguments == {"order_ref": order.order_number, "phone_last4": "5678"}
    assert len(log.result_summary) <= 500


def test_wrong_phone_returns_generic_failure_and_increments_attempts(order_env):
    ctx = order_env["ctx"]
    order = order_env["order"]
    result = execute_tool(
        "get_order_status", {"order_ref": order.order_number, "phone_last4": "0000"}, ctx
    )
    assert result.content["verified"] is False
    assert "verification_failed" in result.flags
    assert [block["type"] for block in result.ui] == ["verification_form"]
    assert result.ui[0]["order_ref"] == order.order_number
    blob = json.dumps(result.content)
    assert "shipped" not in blob and "PTH-1001" not in blob
    order_env["conversation"].refresh_from_db()
    assert order_env["conversation"].failed_attempts == 1
    assert order_env["conversation"].verified_order_refs == []
    assert ToolCallLog.objects.filter(conversation=order_env["conversation"]).count() == 1


def test_fifth_failure_sets_lockout_flag(order_env):
    conversation = order_env["conversation"]
    conversation.failed_attempts = 4
    conversation.save(update_fields=["failed_attempts"])
    result = execute_tool(
        "get_order_status",
        {"order_ref": order_env["order"].order_number, "phone_last4": "0000"},
        order_env["ctx"],
    )
    assert "lockout" in result.flags
    assert result.content["locked_out"] is True
    conversation.refresh_from_db()
    assert conversation.failed_attempts == 5


def test_unknown_order_ref_behaves_like_wrong_phone(order_env):
    result = execute_tool(
        "get_order_status",
        {"order_ref": "ORD-1999-000001", "phone_last4": "5678"},
        order_env["ctx"],
    )
    assert result.content["verified"] is False
    assert "verification_failed" in result.flags
    assert result.content["message"] == (
        "Verification failed. Ask the customer to re-check the order number and phone/email."
    )
    order_env["conversation"].refresh_from_db()
    assert order_env["conversation"].failed_attempts == 1


def test_missing_verification_factor_asks_without_attempt(order_env):
    result = execute_tool(
        "get_order_status", {"order_ref": order_env["order"].order_number}, order_env["ctx"]
    )
    assert result.content.get("needs_verification") is True
    assert [block["type"] for block in result.ui] == ["verification_form"]
    assert result.flags == set()
    order_env["conversation"].refresh_from_db()
    assert order_env["conversation"].failed_attempts == 0


def test_already_verified_order_skips_recheck(order_env):
    conversation = order_env["conversation"]
    conversation.verified_order_refs = [order_env["order"].order_number]
    conversation.failed_attempts = 2
    conversation.save(update_fields=["verified_order_refs", "failed_attempts"])
    result = execute_tool(
        "get_order_status", {"order_ref": order_env["order"].order_number}, order_env["ctx"]
    )
    assert result.content["verified"] is True
    conversation.refresh_from_db()
    assert conversation.failed_attempts == 2


def test_other_customers_order_with_own_phone_is_refused(order_env):
    conversation = order_env["conversation"]
    result = execute_tool(
        "get_order_status",
        {"order_ref": order_env["order"].order_number, "phone_last4": "1111"},
        order_env["ctx"],
    )
    assert result.content["verified"] is False
    assert [block["type"] for block in result.ui] == ["verification_form"]
    blob = json.dumps(result.content)
    assert "shipped" not in blob and "2060" not in blob and "Pathao" not in blob
    assert "ORD-" not in blob or order_env["order"].order_number not in blob
    conversation.refresh_from_db()
    assert conversation.failed_attempts == 1


def test_track_order_requires_verified_ref_then_returns_tracking(order_env):
    ctx = order_env["ctx"]
    order_ref = order_env["order"].order_number
    denied = execute_tool("track_order", {"order_ref": order_ref}, ctx)
    assert denied.content.get("needs_verification") is True
    assert denied.ui == []
    ctx.conversation.verified_order_refs = [order_ref]
    ctx.conversation.save(update_fields=["verified_order_refs"])
    allowed = execute_tool("track_order", {"order_ref": order_ref}, ctx)
    assert allowed.content["order_ref"] == order_ref
    assert allowed.content["courier"] == "Pathao"
    assert allowed.content["tracking_number"] == "PTH-1001"
    assert allowed.ui[0]["type"] == "order_card"


def test_list_my_recent_orders_requires_identity_and_lists_only_that_customer(order_env):
    ctx = order_env["ctx"]
    denied = execute_tool("list_my_recent_orders", {}, ctx)
    assert denied.content.get("needs_verification") is True
    ctx.conversation.verified_customer_phone = order_env["order"].shipping_phone
    ctx.conversation.save(update_fields=["verified_customer_phone"])
    result = execute_tool("list_my_recent_orders", {}, ctx)
    assert [o["order_ref"] for o in result.content["orders"]] == [order_env["order"].order_number]
    blob = json.dumps(result.content)
    assert "buyer@example.com" not in blob and "01712345678" not in blob


def test_search_products_and_check_stock_return_bdt_and_availability(order_env):
    ctx = order_env["ctx"]
    search = execute_tool("search_products", {"query": "পাঞ্জাবি"}, ctx)
    assert len(search.content["products"]) == 1
    product = search.content["products"][0]
    assert product["name"] == "Cotton Panjabi"
    assert product["price"] == "৳1,000"
    assert product["in_stock"] is True
    assert search.ui[0]["type"] == "product_cards"
    assert search.ui[0]["items"][0]["name_bn"] == "কটন পাঞ্জাবি"
    stock = execute_tool("check_stock", {"ref": "TOOL-PAN-M"}, ctx)
    assert stock.content["product"]["stock"] == 5
    assert stock.ui[0]["type"] == "product_cards"
    missing = execute_tool("check_stock", {"ref": "NOPE"}, ctx)
    assert missing.content["found"] is False and missing.ui == []


def test_tool_call_log_masks_email_and_truncates_summary(order_env):
    result = execute_tool(
        "get_order_status",
        {"order_ref": order_env["order"].order_number, "email": "buyer@example.com"},
        order_env["ctx"],
    )
    assert result.content["verified"] is True
    log = ToolCallLog.objects.get(conversation=order_env["conversation"])
    assert log.arguments["email"] == "bu***@example.com"
    assert "buyer@example.com" not in json.dumps(log.arguments)
    assert "buyer@example.com" not in log.result_summary
    assert len(log.result_summary) <= 500


def test_unknown_tool_and_bad_arguments_logged_and_safe(order_env):
    ctx = order_env["ctx"]
    unknown = execute_tool("drop_database", {"sql": "DROP TABLE orders"}, ctx)
    assert unknown.content["error"] == "unknown_tool"
    bad = execute_tool("search_products", {"query": "   "}, ctx)
    assert bad.content["error"] == "invalid_arguments"
    assert ToolCallLog.objects.filter(conversation=ctx.conversation).count() == 2


def test_build_order_card_terminal_and_unknown_statuses():
    from apps.chat.connectors.base import OrderInfo

    base = dict(
        payment_status="paid",
        total=Decimal("100.00"),
        currency="BDT",
        customer_phone="01712345678",
        customer_email="a@example.com",
    )
    cancelled = build_order_card(OrderInfo(order_ref="ORD-1", status="cancelled", **base))
    assert cancelled["terminal"] is True
    assert all(step["done"] is False for step in cancelled["steps"])
    delivered = build_order_card(OrderInfo(order_ref="ORD-1", status="delivered", **base))
    assert delivered["terminal"] is False
    assert all(step["done"] for step in delivered["steps"])
    unknown = build_order_card(OrderInfo(order_ref="ORD-1", status="weird_status", **base))
    assert unknown["status_label_en"] == "Weird Status"
