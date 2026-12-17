import json

import pytest

from apps.common.llm import LLMNotConfiguredError
from apps.ingestion.concepts import CanonicalColumn, CanonicalSchema, CanonicalTable
from apps.ingestion.mapping import propose_mapping
from apps.ingestion.models import IngestionEvent, SchemaMapping
from apps.ingestion.parsers import parse_prisma
from tests.conftest import llm_response
from tests.ingestion_helpers import REPO_FIXTURES, make_connection

pytestmark = pytest.mark.django_db


ALL_REQUIRED_PROPOSALS = {
    "mappings": [
        {"concept": "customers", "table_name": "User", "column_name": "id", "confidence": 0.9},
        {"concept": "products", "table_name": "Product", "column_name": "id", "confidence": 0.9},
        {"concept": "orders", "table_name": "orders", "column_name": "id", "confidence": 0.92},
        {
            "concept": "order_items",
            "table_name": "order_items",
            "column_name": "id",
            "confidence": 0.9,
        },
        {
            "concept": "order_status",
            "table_name": "orders",
            "column_name": "status",
            "confidence": 0.9,
            "config": {"value_map": {"delivered": ["DELIVERED"], "pending": ["PENDING"]}},
        },
        {"concept": "total", "table_name": "orders", "column_name": "total", "confidence": 0.9},
        {
            "concept": "order_ref",
            "table_name": "orders",
            "column_name": "order_number",
            "confidence": 0.9,
        },
        {
            "concept": "order_customer_fk",
            "table_name": "orders",
            "column_name": "user_id",
            "confidence": 0.85,
        },
    ]
}


def schema():
    return parse_prisma(REPO_FIXTURES / "node_prisma_shop" / "prisma" / "schema.prisma")


def test_llm_receives_only_schema_names_types_no_rows(business, fake_llm):
    fake = fake_llm([llm_response(json.dumps(ALL_REQUIRED_PROPOSALS))])
    connection = make_connection(business)
    propose_mapping(connection, schema())
    messages = fake.calls[0]["messages"]
    prompt = " ".join(message["content"] for message in messages)
    assert "TABLE orders" in prompt
    assert "order_number" in prompt
    assert "decimal" in prompt.lower() or "OrderStatus" in prompt
    assert "INSERT INTO" not in prompt.upper()
    assert "ROW-DATA-SENTINEL" not in prompt
    assert fake.calls[0]["json_schema"] is not None


def test_valid_proposal_persisted_with_confidence(business, fake_llm):
    fake_llm([llm_response(json.dumps(ALL_REQUIRED_PROPOSALS))])
    connection = make_connection(business)
    mappings = propose_mapping(connection, schema())
    assert mappings
    saved = {row.concept: row for row in mappings}
    for concept in ("customers", "products", "orders", "order_items", "order_status", "total"):
        assert concept in saved
    assert saved["orders"].confidence == pytest.approx(0.92)
    assert saved["orders"].confirmed is False
    assert saved["order_status"].config["value_map"]["delivered"] == ["DELIVERED"]
    assert SchemaMapping.objects.filter(connection=connection).count() >= 6


def test_invalid_table_or_column_proposals_dropped(business, fake_llm):
    payload = {
        "mappings": [
            {
                "concept": "orders",
                "table_name": "does_not_exist",
                "column_name": "id",
                "confidence": 0.9,
            },
            {
                "concept": "customers",
                "table_name": "User",
                "column_name": "nope",
                "confidence": 0.9,
            },
            {
                "concept": "products",
                "table_name": "Product",
                "column_name": "id",
                "confidence": 0.88,
            },
        ]
    }
    fake_llm([llm_response(json.dumps(payload))])
    connection = make_connection(business)
    rows = {row.concept: row for row in propose_mapping(connection, schema())}
    # Invalid LLM proposals are dropped; heuristic proposals still fill safe defaults.
    assert rows["orders"].confidence <= 0.4
    assert rows["customers"].confidence <= 0.4
    assert rows["customers"].column_name == "id"
    assert rows["products"].table_name == "Product"
    assert rows["products"].confidence == pytest.approx(0.88)


def test_order_status_value_map_validated(business, fake_llm):
    payload = {
        "mappings": [
            {
                "concept": "order_status",
                "table_name": "orders",
                "column_name": "status",
                "confidence": 0.9,
                "config": {"value_map": {"bogus_status": ["PENDING"]}},
            }
        ]
    }
    fake_llm([llm_response(json.dumps(payload))])
    connection = make_connection(business)
    rows = {row.concept: row for row in propose_mapping(connection, schema())}
    status_row = rows.get("order_status")
    assert status_row is None or "bogus_status" not in (status_row.config or {}).get(
        "value_map", {}
    )


def test_llm_failure_falls_back_to_heuristic_low_confidence_proposals(business, fake_llm):
    fake_llm([LLMNotConfiguredError()])
    connection = make_connection(business)
    rows = propose_mapping(connection, schema())
    assert rows
    for row in rows:
        assert row.confidence <= 0.4
        assert row.confirmed is False
    concepts = {row.concept for row in rows}
    assert {"orders", "order_status", "total", "customers", "products"} <= concepts
    event = IngestionEvent.objects.filter(connection=connection, step="propose").first()
    assert event is not None and event.level == "warning"


def test_llm_proposal_out_of_schema_columns_never_persisted(business, fake_llm):
    fake_llm(
        [
            llm_response(
                json.dumps(
                    {
                        "mappings": [
                            {
                                "concept": "total",
                                "table_name": "orders",
                                "column_name": "password_hash",
                                "confidence": 0.9,
                            }
                        ]
                    }
                )
            )
        ]
    )
    connection = make_connection(business)
    rows = {row.concept: row for row in propose_mapping(connection, schema())}
    assert rows["total"].column_name != "password_hash"
    assert rows["total"].confidence <= 0.4


def test_heuristics_handle_minimal_schema(business, fake_llm):
    fake_llm([LLMNotConfiguredError()])
    connection = make_connection(business)
    minimal = CanonicalSchema(
        tables=[
            CanonicalTable(
                name="orders",
                columns=[
                    CanonicalColumn(name="id", type="integer", primary_key=True),
                    CanonicalColumn(name="status", type="text"),
                    CanonicalColumn(name="total", type="decimal"),
                ],
                primary_key=["id"],
            )
        ]
    )
    rows = {row.concept: row for row in propose_mapping(connection, minimal)}
    assert rows["orders"].table_name == "orders"
    assert rows["order_status"].column_name == "status"
    assert rows["total"].column_name == "total"
