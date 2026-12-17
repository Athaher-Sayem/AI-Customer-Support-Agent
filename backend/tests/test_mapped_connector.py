from decimal import Decimal

import pytest
from sqlalchemy import event, text

from apps.chat.connectors.base import CustomerRef, MappingDriftError
from apps.chat.connectors.mapped_db import MappedDatabaseConnector
from apps.chat.connectors.registry import get_connector
from apps.chat.models import Conversation, Message, ToolCallLog
from apps.chat.services import send_message
from apps.chat.tools import ToolContext, execute_tool
from apps.tickets.models import Ticket
from tests.conftest import llm_json, llm_tool_call
from tests.ingestion_helpers import (
    make_snapshot,
    ns_engine,  # noqa: F401 - pytest fixture
    ns_schema,
    setup_mapped_connection,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def mapped(business, ns_engine):  # noqa: F811
    connection = setup_mapped_connection(business)
    connector = MappedDatabaseConnector(business, connection, engine=ns_engine)
    return connection, connector


def test_get_order_returns_mapped_order_with_status_and_masked_pipeline(business, mapped):
    connection, connector = mapped
    order = connector.get_order("ORD-2026-000101")
    assert order is not None
    assert order.order_ref == "ORD-2026-000101"
    assert order.status == "delivered"
    assert order.total == Decimal("2500.00")
    assert order.tracking_number == "TRK-99"
    assert order.payment_status == "paid"
    assert order.customer_phone == "+8801712345678"
    assert order.customer_email == "rahim@example.com"
    assert len(order.items) == 1
    assert order.items[0].product_name == "Aarong Panjabi"
    assert order.items[0].quantity == 2
    assert order.items[0].unit_price == Decimal("1250.00")
    assert order.items[0].line_total == Decimal("2500.00")

    conversation = Conversation.objects.create(business=business)
    ctx = ToolContext(conversation=conversation, connector=connector)
    result = execute_tool(
        "get_order_status",
        {"order_ref": "ORD-2026-000101", "phone_last4": "5678"},
        ctx,
    )
    assert result.content["verified"] is True
    assert result.content["status"] == "delivered"
    assert result.content["status_label_en"] == "Delivered"
    assert result.content["customer_phone_masked"] == "01*******78"
    assert result.content["customer_email_masked"] == "ra***@example.com"
    raw = str(result.content)
    assert "+8801712345678" not in raw
    assert "rahim@example.com" not in raw
    assert result.ui[0]["type"] == "order_card"
    assert result.ui[0]["status"] == "delivered"
    log = ToolCallLog.objects.get(conversation=conversation)
    assert "+8801712345678" not in log.result_summary
    assert "rahim@example.com" not in log.result_summary


def test_list_recent_orders_matches_normalized_phone_and_email(business, mapped):
    _, connector = mapped
    by_phone = connector.list_recent_orders(CustomerRef(phone="01712345678"))
    assert {order.order_ref for order in by_phone} == {
        "ORD-2026-000102",
        "ORD-2026-000101",
    }
    by_plus = connector.list_recent_orders(CustomerRef(phone="+880 1712-345678"))
    assert len(by_plus) == 2
    by_email = connector.list_recent_orders(CustomerRef(email="RAHIM@example.com"))
    assert len(by_email) == 2
    no_match = connector.list_recent_orders(CustomerRef(phone="01999999999"))
    assert no_match == []
    injection = connector.list_recent_orders(CustomerRef(phone="'; DROP TABLE ns_orders;--"))
    assert injection == []


def test_search_products_and_check_stock_bound_parameters(
    business, mapped, ns_engine  # noqa: F811
):
    _, connector = mapped
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append((statement, parameters))

    event.listen(ns_engine, "before_cursor_execute", capture)
    try:
        products = connector.search_products("Panjabi")
        assert [product.name for product in products] == ["Aarong Panjabi"]
        assert products[0].price == Decimal("1250.00")
        assert products[0].ref == "PAN-001"

        injection_products = connector.search_products("'; DROP TABLE ns_products;--")
        assert injection_products == []

        product = connector.check_stock("PAN-001")
        assert product is not None
        assert product.stock == 7
        assert product.in_stock is True
        assert connector.check_stock("SAR-002").in_stock is False
        assert connector.get_product("missing-ref") is None
        assert connector.get_product("1").name == "Aarong Panjabi"
    finally:
        event.remove(ns_engine, "before_cursor_execute", capture)

    queries = [(sql, params) for sql, params in statements if "ns_products" in sql]
    assert queries
    for sql, _params in queries:
        assert "DROP TABLE" not in sql.upper().replace("NS_PRODUCTS", "")
    panjabi = [sql for sql, _ in queries if "LIKE" in sql.upper() or "like" in sql]
    assert panjabi
    assert "Panjabi" not in panjabi[0]
    assert any("%panjabi%" in str(params) for _, params in queries)
    with ns_engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM ns_products")).scalar() == 3


def test_dropped_column_raises_mapping_drift_and_tool_returns_graceful_error_and_escalates(
    business, ns_engine, fake_embeddings, fake_llm, monkeypatch  # noqa: F811
):
    connection = setup_mapped_connection(business)
    schema = ns_schema()
    orders = schema.find_table("ns_orders")
    orders.columns = [column for column in orders.columns if column.name != "total"]
    make_snapshot(connection, schema)
    connector = MappedDatabaseConnector(business, connection, engine=ns_engine)
    conversation = Conversation.objects.create(business=business)
    ctx = ToolContext(conversation=conversation, connector=connector)
    result = execute_tool(
        "get_order_status", {"order_ref": "ORD-2026-000101", "phone_last4": "5678"}, ctx
    )
    assert result.content["error"] == "connector_unavailable"
    assert "connector_error" in result.flags

    monkeypatch.setattr("apps.chat.connectors.mapped_db.get_engine", lambda conn: ns_engine)
    fake_llm(
        [
            llm_tool_call(
                "get_order_status", {"order_ref": "ORD-2026-000101", "phone_last4": "5678"}
            ),
            llm_json(answer="The order is delivered.", answerable=True, confidence=0.95),
        ]
    )
    bot_message, result = send_message(conversation, "Where is my order ORD-2026-000101?")
    ticket = Ticket.objects.get(conversation=conversation)
    assert ticket.priority == "high"
    assert ticket.reason == "other"
    assert result.needs_human is True
    assert result.ticket_id == ticket.id
    assert bot_message is not None


def test_unknown_table_in_mapping_rejected_by_allowlist(business, mapped):
    connection, _ = mapped
    stale = connection.mappings.get(concept="products")
    stale.table_name = "ns_unknown_table"
    stale.save(update_fields=["table_name", "updated_at"])
    connector = MappedDatabaseConnector(business, connection, engine=connector_engine(mapped))
    with pytest.raises(MappingDriftError):
        connector.search_products("Panjabi")


def connector_engine(mapped):
    return mapped[1]._engine


def test_null_total_or_unknown_status_does_not_crash(business, mapped):
    connection, connector = mapped
    unknown = connector.get_order("ORD-2026-000102")
    assert unknown is not None
    assert unknown.status == "weird_status"
    assert unknown.total == Decimal("100.00")
    conversation = Conversation.objects.create(business=business)
    ctx = ToolContext(conversation=conversation, connector=connector)
    result = execute_tool("get_order_status", {"order_ref": "ORD-2026-000102"}, ctx)
    # Without verification args the tool asks for verification rather than crashing.
    assert result.content.get("needs_verification") is True
    result = execute_tool(
        "get_order_status", {"order_ref": "ORD-2026-000102", "phone_last4": "5678"}, ctx
    )
    assert result.ui[0]["status_label_en"] == "Weird Status"

    null_total = execute_tool(
        "get_order_status", {"order_ref": "ORD-2026-000103", "phone_last4": "5678"}, ctx
    )
    assert null_total.content["error"] == "connector_unavailable"
    assert "connector_error" in null_total.flags


def test_registry_prefers_confirmed_mapped_connection_over_demo(business, other_business):
    business.is_demo_store = True
    business.save(update_fields=["is_demo_store", "updated_at"])
    assert get_connector(business).__class__.__name__ == "DemoStoreConnector"
    assert get_connector(other_business).__class__.__name__ == "NoopConnector"
    connection = setup_mapped_connection(business)
    connector = get_connector(business)
    assert isinstance(connector, MappedDatabaseConnector)
    assert connector.connection.id == connection.id
    connector.close()


def test_bot_answers_where_is_my_order_against_mapped_db(
    business, ns_engine, fake_embeddings, fake_llm, monkeypatch  # noqa: F811
):
    setup_mapped_connection(business)
    fake = fake_llm(
        [
            llm_tool_call(
                "get_order_status", {"order_ref": "ORD-2026-000101", "phone_last4": "5678"}
            ),
            llm_json(answer="Your order is delivered.", answerable=True, confidence=0.95),
        ]
    )
    monkeypatch.setattr("apps.chat.connectors.mapped_db.get_engine", lambda conn: ns_engine)
    conversation = Conversation.objects.create(business=business, language="en")
    bot_message, result = send_message(conversation, "Where is my order ORD-2026-000101?")
    assert result.reply == "Your order is delivered."
    assert result.needs_human is False
    assert result.ui and result.ui[0]["type"] == "order_card"
    assert result.ui[0]["order_ref"] == "ORD-2026-000101"
    assert result.ui[0]["status"] == "delivered"
    assert bot_message is not None and bot_message.role == "bot"
    assert isinstance(bot_message, Message)
    assert Ticket.objects.count() == 0
    assert fake.calls and fake.calls[0]["tools"]
