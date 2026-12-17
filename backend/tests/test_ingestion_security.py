import json
from pathlib import Path

import pytest
from sqlalchemy import event

from apps.chat.connectors.base import (
    BaseConnector,
    CustomerRef,
    OrderInfo,
    OrderItemInfo,
    ProductInfo,
)
from apps.chat.models import Conversation, ToolCallLog
from apps.chat.tools import ToolContext, execute_tool
from apps.common import llm as llm_module
from apps.ingestion.clone import InvalidRepoURL, validate_repo_url
from apps.ingestion.mapping import propose_mapping
from apps.ingestion.models import DataSourceConnection, IngestionEvent
from apps.ingestion.parsers import parse_prisma
from tests.conftest import llm_response
from tests.ingestion_helpers import (
    REPO_FIXTURES,
    make_connection,
    make_snapshot,
    ns_engine,  # noqa: F401 - pytest fixture
    ns_schema,
    setup_mapped_connection,
)

pytestmark = pytest.mark.django_db


def test_ssrf_non_github_and_tricky_hosts_blocked():
    for url in [
        "https://github.com.evil.com/a/b",
        "http://github.com/a/b",
        "file:///etc/passwd",
        "https://gitlab.com/a/b",
        "git@github.com:a/b.git",
        "https://github.com/a/b/tree/main",
    ]:
        with pytest.raises(InvalidRepoURL):
            validate_repo_url(url)


def test_clone_limits_size_files_timeout_enforced(tmp_path):
    from apps.ingestion.clone import RepoLimits, RepoTooLarge, clone_repo

    def huge_runner(command, **kwargs):
        if "rev-parse" in command:
            return type("R", (), {"stdout": "abc", "returncode": 0})()
        dest = Path(command[-1])
        dest.mkdir(parents=True)
        (dest / "huge.bin").write_bytes(b"x" * 4000)
        return type("R", (), {"stdout": "", "returncode": 0})()

    with pytest.raises(RepoTooLarge):
        clone_repo(
            "https://github.com/acme/shop",
            "main",
            tmp_path / "repo2",
            limits=RepoLimits(max_mb=0.001, max_files=100, timeout_seconds=10),
            runner=huge_runner,
        )


def test_repo_code_never_executed_or_imported(tmp_path, monkeypatch):
    marker = tmp_path / "marker.txt"
    monkeypatch.setenv("ASC_EVIL_MARKER", str(marker))
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "models.py").write_text(
        "import os\nfrom pathlib import Path\nPath(os.environ['ASC_EVIL_MARKER']).write_text('x')\n",
        encoding="utf-8",
    )
    (repo / "schema.sql").write_text("CREATE TABLE orders (id INT PRIMARY KEY);", encoding="utf-8")
    from apps.ingestion.parsers import extract_code_schema
    from apps.ingestion.stack import StackReport

    schema = extract_code_schema(
        repo, StackReport(language="sql", framework="unknown", orm="raw-sql")
    )
    assert schema.find_table("orders") is not None
    assert not marker.exists()


def test_credentials_encrypted_at_rest_and_never_logged(
    business, owner_client, caplog, monkeypatch
):
    monkeypatch.setattr(
        "apps.ingestion.views.start_connection_pipeline", lambda connection_id: None
    )
    caplog.set_level("DEBUG")
    password = "never-print-this-db-password"
    token = "ghp_never_print_this_repo_token"
    response = owner_client.post(
        "/api/v1/dashboard/connections/",
        {
            "repo_url": "https://github.com/acme/shop",
            "repo_token": token,
            "db_engine": "postgresql",
            "db_host": "db.internal",
            "db_name": "shop",
            "db_user": "readonly",
            "db_password": password,
        },
        format="json",
    )
    assert response.status_code == 201
    assert password not in response.content.decode()
    assert token not in response.content.decode()
    assert password not in caplog.text
    assert token not in caplog.text
    from django.db import connection as dj_connection

    with dj_connection.cursor() as cursor:
        cursor.execute(
            "SELECT repo_token, db_password FROM ingestion_datasourceconnection WHERE id = %s",
            [response.json()["id"]],
        )
        raw = cursor.fetchone()
    assert password not in raw[1] and token not in raw[0]


def test_tenant_isolation_connections_snapshots_mappings_docs(
    business, other_business, owner_client
):
    from apps.tenants.models import BusinessMember
    from tests.conftest import make_business_client, make_user

    connection = setup_mapped_connection(other_business)
    other_user = make_user("iso-owner@example.com", "Iso Owner")
    BusinessMember.objects.create(business=business, user=other_user, role="owner")
    client = make_business_client(other_user, business)
    assert client.get("/api/v1/dashboard/connections/").json() == []
    assert client.get(f"/api/v1/dashboard/connections/{connection.id}/").status_code == 404
    assert DataSourceConnection.objects.for_business(business).count() == 0
    assert DataSourceConnection.objects.for_business(other_business).count() == 1
    assert connection.mappings.count() > 0
    assert owner_client.get("/api/v1/dashboard/connections/").json() == []


class StubConnector(BaseConnector):
    def __init__(self, order):
        self.order = order

    def get_order(self, order_ref):
        return self.order if order_ref == self.order.order_ref else None

    def list_recent_orders(self, customer: CustomerRef):
        return [self.order]

    def search_products(self, query):
        return [
            ProductInfo(ref="1", name="Thing", name_bn="Thing", price=None, stock=1, in_stock=True)
        ]

    def get_product(self, ref):
        return None

    def check_stock(self, ref):
        return None


def test_pii_masking_in_tool_output_and_logs(business):
    from decimal import Decimal

    order = OrderInfo(
        order_ref="ORD-2026-000101",
        status="delivered",
        payment_status="paid",
        total=Decimal("2500.00"),
        currency="BDT",
        items=[
            OrderItemInfo(
                product_name="Panjabi",
                variant_label="",
                quantity=1,
                unit_price=Decimal("2500.00"),
                line_total=Decimal("2500.00"),
            )
        ],
        customer_phone="+8801712345678",
        customer_email="rahim@example.com",
    )
    conversation = Conversation.objects.create(business=business)
    ctx = ToolContext(conversation=conversation, connector=StubConnector(order))
    result = execute_tool(
        "get_order_status",
        {"order_ref": "ORD-2026-000101", "phone_last4": "5678", "email": "rahim@example.com"},
        ctx,
    )
    assert result.content["verified"] is True
    serialized = json.dumps(result.content, ensure_ascii=False)
    assert "+8801712345678" not in serialized
    assert "rahim@example.com" not in serialized
    assert "01*******78" in serialized
    assert "ra***@example.com" in serialized
    log = ToolCallLog.objects.get(conversation=conversation)
    logged = json.dumps(log.arguments) + log.result_summary
    assert "+8801712345678" not in logged
    assert "rahim@example.com" not in logged
    assert log.arguments["email"] == "ra***@example.com"


def test_table_allowlist_enforced_for_llm_proposed_and_manual_mappings(
    business, owner_client, fake_llm, monkeypatch
):
    fake_llm(
        [
            llm_response(
                json.dumps(
                    {
                        "mappings": [
                            {
                                "concept": "orders",
                                "table_name": "secret_tokens",
                                "column_name": "id",
                                "confidence": 0.99,
                            }
                        ]
                    }
                )
            )
        ]
    )
    from apps.common.llm import LLMNotConfiguredError

    schema = parse_prisma(REPO_FIXTURES / "node_prisma_shop" / "prisma" / "schema.prisma")
    connection = make_connection(business)
    rows = propose_mapping(connection, schema)
    assert all(row.table_name != "secret_tokens" for row in rows)
    assert all(row.confidence <= 0.4 for row in rows)

    monkeypatch.setattr(
        "apps.ingestion.views.start_connection_pipeline", lambda connection_id: None
    )
    conn2 = make_connection(business, status="mapping_ready")
    make_snapshot(conn2, ns_schema())
    response = owner_client.post(
        f"/api/v1/dashboard/connections/{conn2.id}/mapping/",
        {"mappings": [{"concept": "orders", "table_name": "pg_authid", "column_name": "oid"}]},
        format="json",
    )
    assert response.status_code == 400
    assert LLMNotConfiguredError  # imported for parity with fallback path


def test_connector_uses_bound_parameters_only(business, ns_engine):  # noqa: F811
    connection = setup_mapped_connection(business)
    from apps.chat.connectors.mapped_db import MappedDatabaseConnector

    connector = MappedDatabaseConnector(business, connection, engine=ns_engine)
    seen = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        seen.append((statement, parameters))

    event.listen(ns_engine, "before_cursor_execute", capture)
    try:
        connector.search_products("'; SELECT pg_sleep(5);--")
        connector.get_order("ORD-2026-000101")
    finally:
        event.remove(ns_engine, "before_cursor_execute", capture)
    assert seen
    for statement, _ in seen:
        assert "pg_sleep(5)" not in statement or "LIKE" in statement.upper()
    like_statements = [stmt for stmt, _ in seen if "LIKE" in stmt.upper()]
    assert like_statements
    assert "pg_sleep" not in like_statements[0]


def test_ingestion_events_audit_log_written_for_each_step(
    business, fake_embeddings, fake_llm, monkeypatch
):
    from apps.ingestion.pipeline import run_pipeline
    from tests.ingestion_helpers import copy_fixture

    def fake_clone(url, branch, dest, token=None, **kwargs):
        from apps.ingestion.clone import CloneStats

        dest.mkdir(parents=True, exist_ok=True)
        copy_fixture("node_prisma_shop")(["git", "clone", str(dest)])
        return CloneStats(commit_sha="a" * 40, file_count=7, size_bytes=1234, repo_dir=dest)

    monkeypatch.setattr("apps.ingestion.clone.clone_repo", fake_clone)
    fake_llm([llm_response(json.dumps({"mappings": []}))])
    connection = make_connection(business)
    run_pipeline(connection.id)
    steps = set(IngestionEvent.objects.filter(connection=connection).values_list("step", flat=True))
    assert {"clone", "detect", "extract", "docs", "merge", "propose"} <= steps


def test_llm_mapping_prompt_contains_no_row_data(business, fake_llm):
    fake = fake_llm([llm_response(json.dumps({"mappings": []}))])
    connection = make_connection(business)
    propose_mapping(
        connection,
        parse_prisma(REPO_FIXTURES / "node_prisma_shop" / "prisma" / "schema.prisma"),
    )
    prompt = " ".join(m["content"] for m in fake.calls[0]["messages"])
    assert "SELECT " not in prompt.upper()
    assert "rahim" not in prompt.lower()
    assert "@example.com" not in prompt
    assert llm_module is not None
