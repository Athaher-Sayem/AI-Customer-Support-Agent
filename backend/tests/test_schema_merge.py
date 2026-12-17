import pytest

from apps.ingestion.concepts import (
    CanonicalColumn,
    CanonicalForeignKey,
    CanonicalSchema,
    CanonicalTable,
)
from apps.ingestion.merge import merge_schemas, save_schema_snapshot
from apps.ingestion.models import SchemaSnapshot
from tests.ingestion_helpers import make_connection

pytestmark = pytest.mark.django_db


def table(name, columns, pk=None, fks=None):
    return CanonicalTable(
        name=name,
        columns=[CanonicalColumn(name=n, type=t) for n, t in columns],
        primary_key=[pk or columns[0][0]],
        foreign_keys=fks or [],
    )


def test_merge_live_wins_types_and_code_adds_missing_tables():
    code = CanonicalSchema(
        tables=[
            table("orders", [("id", "integer"), ("total", "decimal(10,2)")]),
            table("coupons", [("id", "integer"), ("code", "text")]),
        ]
    )
    live = CanonicalSchema(
        tables=[
            table("orders", [("id", "integer"), ("total", "numeric(12,2)"), ("status", "text")])
        ]
    )
    merged = merge_schemas(code, live)
    names = {t.name for t in merged.tables}
    assert names == {"orders", "coupons"}
    orders = merged.find_table("orders")
    cols = {c.name: c.type for c in orders.columns}
    assert cols["total"] == "numeric(12,2)"
    assert cols["status"] == "text"
    assert merged.find_table("coupons") is not None


def test_merge_records_conflicts_without_failing():
    code = CanonicalSchema(
        tables=[table("orders", [("id", "integer"), ("total", "decimal(10,2)")])]
    )
    live = CanonicalSchema(
        tables=[table("orders", [("id", "integer"), ("total", "numeric(12,2)")])]
    )
    merged = merge_schemas(code, live)
    assert merged.conflicts
    assert any("total" in conflict and "using live" in conflict for conflict in merged.conflicts)


def test_merge_handles_only_code_or_only_live():
    code = CanonicalSchema(tables=[table("orders", [("id", "integer")])])
    live = CanonicalSchema(tables=[table("products", [("id", "integer")])])
    assert {t.name for t in merge_schemas(code, None).tables} == {"orders"}
    assert {t.name for t in merge_schemas(None, live).tables} == {"products"}
    assert {t.name for t in merge_schemas(None, None).tables} == set()
    fk = CanonicalForeignKey(columns=["order_id"], ref_table="orders")
    live_with_fk = CanonicalSchema(
        tables=[table("order_items", [("id", "integer"), ("order_id", "integer")], fks=[fk])]
    )
    merged = merge_schemas(code, live_with_fk)
    assert merged.find_table("order_items").foreign_keys[0].ref_table == "orders"


def test_save_and_latest_roundtrip(business):
    connection = make_connection(business)
    schema = CanonicalSchema(tables=[table("orders", [("id", "integer"), ("total", "decimal")])])
    save_schema_snapshot(connection, schema, "code")
    saved = save_schema_snapshot(connection, schema, "merged")
    assert SchemaSnapshot.latest_for(connection).id == saved.id
    assert SchemaSnapshot.latest_for(connection).source == "merged"
    assert SchemaSnapshot.latest_for(connection).canonical["tables"][0]["name"] == "orders"
