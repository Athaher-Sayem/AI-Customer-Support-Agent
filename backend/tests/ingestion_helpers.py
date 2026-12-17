import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

REPO_FIXTURES = Path(__file__).parent / "fixtures" / "repos"


def copy_fixture(source_name: str, commit_sha: str = "a" * 40):
    """Return a fake git runner that copies a fixture repo instead of cloning."""

    def runner(command, **kwargs):
        if "rev-parse" in command:
            return SimpleNamespace(stdout=commit_sha + "\n", returncode=0, stderr="")
        dest = Path(command[-1])
        source = REPO_FIXTURES / source_name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(source, dest)
        return SimpleNamespace(stdout="", returncode=0, stderr="")

    return runner


def copy_dir_runner(source_dir: Path, commit_sha: str = "b" * 40):
    def runner(command, **kwargs):
        if "rev-parse" in command:
            return SimpleNamespace(stdout=commit_sha + "\n", returncode=0, stderr="")
        dest = Path(command[-1])
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(source_dir, dest)
        return SimpleNamespace(stdout="", returncode=0, stderr="")

    return runner


def make_connection(business, **overrides):
    from apps.ingestion.models import DataSourceConnection

    data = {
        "business": business,
        "repo_url": "https://github.com/acme/node-prisma-shop",
        "branch": "main",
    }
    data.update(overrides)
    return DataSourceConnection.objects.create(**data)


def make_snapshot(connection, schema, source="merged"):
    from apps.ingestion.models import SchemaSnapshot

    return SchemaSnapshot.objects.create(
        business=connection.business,
        connection=connection,
        source=source,
        canonical=schema.model_dump(),
    )


def make_mapping(
    connection, concept, table, column="", config=None, confidence=0.8, confirmed=True
):
    from apps.ingestion.models import SchemaMapping

    return SchemaMapping.objects.update_or_create(
        connection=connection,
        concept=concept,
        defaults={
            "business": connection.business,
            "table_name": table,
            "column_name": column,
            "config": config or {},
            "confidence": confidence,
            "confirmed": confirmed,
        },
    )[0]


def pg_url_from_django():
    from django.db import connection as dj_connection

    params = dj_connection.settings_dict
    return URL.create(
        drivername="postgresql+psycopg",
        username=params["USER"],
        password=params["PASSWORD"],
        host=params["HOST"] or "localhost",
        port=int(params["PORT"] or 5432),
        database=params["NAME"],
    )


@pytest.fixture
def ns_engine():
    engine = create_engine(pg_url_from_django(), pool_pre_ping=True)
    ddl = [
        "DROP TABLE IF EXISTS ns_order_items CASCADE",
        "DROP TABLE IF EXISTS ns_orders CASCADE",
        "DROP TABLE IF EXISTS ns_products CASCADE",
        "DROP TABLE IF EXISTS ns_customers CASCADE",
        """CREATE TABLE ns_customers (
            id SERIAL PRIMARY KEY,
            name VARCHAR(150) NOT NULL,
            phone VARCHAR(32),
            email VARCHAR(255) UNIQUE
        )""",
        """CREATE TABLE ns_products (
            id SERIAL PRIMARY KEY,
            name VARCHAR(200) NOT NULL,
            sku VARCHAR(64) UNIQUE,
            price NUMERIC(10, 2),
            stock INTEGER
        )""",
        """CREATE TABLE ns_orders (
            id SERIAL PRIMARY KEY,
            order_number VARCHAR(64) NOT NULL,
            customer_id INTEGER REFERENCES ns_customers(id),
            status VARCHAR(32),
            total NUMERIC(10, 2),
            tracking_number VARCHAR(64),
            payment_status VARCHAR(32),
            created_at TIMESTAMP
        )""",
        """CREATE TABLE ns_order_items (
            id SERIAL PRIMARY KEY,
            order_id INTEGER REFERENCES ns_orders(id),
            product_id INTEGER REFERENCES ns_products(id),
            quantity INTEGER,
            unit_price NUMERIC(10, 2)
        )""",
        "INSERT INTO ns_customers (id, name, phone, email) VALUES "
        "(1, 'Rahim Uddin', '+8801712345678', 'rahim@example.com')",
        "INSERT INTO ns_products (id, name, sku, price, stock) VALUES "
        "(1, 'Aarong Panjabi', 'PAN-001', 1250.00, 7), "
        "(2, 'Jamdani Saree', 'SAR-002', 3200.00, 0), "
        "(3, 'Sundarban Honey', 'HON-003', 850.00, 12)",
        "INSERT INTO ns_orders (id, order_number, customer_id, status, total, tracking_number, "
        "payment_status, created_at) VALUES "
        "(1, 'ORD-2026-000101', 1, 'completed', 2500.00, 'TRK-99', 'paid', '2026-01-15 10:30:00'), "
        "(2, 'ORD-2026-000102', 1, 'weird_status', 100.00, NULL, NULL, '2026-01-16 09:00:00'), "
        "(3, 'ORD-2026-000103', 1, 'pending', NULL, NULL, 'unpaid', '2026-01-17 09:00:00')",
        "INSERT INTO ns_order_items (id, order_id, product_id, quantity, unit_price) VALUES "
        "(1, 1, 1, 2, 1250.00)",
        "SELECT setval(pg_get_serial_sequence('ns_customers', 'id'), 10)",
        "SELECT setval(pg_get_serial_sequence('ns_products', 'id'), 10)",
        "SELECT setval(pg_get_serial_sequence('ns_orders', 'id'), 10)",
        "SELECT setval(pg_get_serial_sequence('ns_order_items', 'id'), 10)",
    ]
    with engine.begin() as conn:
        for statement in ddl:
            conn.execute(text(statement))
    yield engine
    with engine.begin() as conn:
        for table in ("ns_order_items", "ns_orders", "ns_products", "ns_customers"):
            conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
    engine.dispose()


def ns_schema():
    from apps.ingestion.concepts import (
        CanonicalColumn,
        CanonicalForeignKey,
        CanonicalSchema,
        CanonicalTable,
    )

    def col(name, type_="text", nullable=True, primary_key=False, unique=False):
        return CanonicalColumn(
            name=name, type=type_, nullable=nullable, primary_key=primary_key, unique=unique
        )

    return CanonicalSchema(
        tables=[
            CanonicalTable(
                name="ns_customers",
                columns=[
                    col("id", "integer", False, True),
                    col("name"),
                    col("phone", nullable=True),
                    col("email", unique=True),
                ],
                primary_key=["id"],
            ),
            CanonicalTable(
                name="ns_products",
                columns=[
                    col("id", "integer", False, True),
                    col("name"),
                    col("sku", unique=True),
                    col("price", "numeric(10, 2)"),
                    col("stock", "integer"),
                ],
                primary_key=["id"],
            ),
            CanonicalTable(
                name="ns_orders",
                columns=[
                    col("id", "integer", False, True),
                    col("order_number"),
                    col("customer_id", "integer"),
                    col("status"),
                    col("total", "numeric(10, 2)"),
                    col("tracking_number", nullable=True),
                    col("payment_status", nullable=True),
                    col("created_at", "timestamp without time zone", nullable=True),
                ],
                primary_key=["id"],
                foreign_keys=[
                    CanonicalForeignKey(columns=["customer_id"], ref_table="ns_customers")
                ],
            ),
            CanonicalTable(
                name="ns_order_items",
                columns=[
                    col("id", "integer", False, True),
                    col("order_id", "integer"),
                    col("product_id", "integer"),
                    col("quantity", "integer"),
                    col("unit_price", "numeric(10, 2)"),
                ],
                primary_key=["id"],
                foreign_keys=[
                    CanonicalForeignKey(columns=["order_id"], ref_table="ns_orders"),
                    CanonicalForeignKey(columns=["product_id"], ref_table="ns_products"),
                ],
            ),
        ]
    )


NS_MAPPINGS = [
    ("customers", "ns_customers", "id", {}),
    ("products", "ns_products", "id", {}),
    ("orders", "ns_orders", "id", {}),
    ("order_items", "ns_order_items", "id", {}),
    (
        "order_status",
        "ns_orders",
        "status",
        {"value_map": {"delivered": ["completed", "done"], "cancelled": ["void"]}},
    ),
    ("total", "ns_orders", "total", {}),
    ("order_ref", "ns_orders", "order_number", {}),
    ("order_customer_fk", "ns_orders", "customer_id", {}),
    ("order_item_order_fk", "ns_order_items", "order_id", {}),
    ("order_item_product_fk", "ns_order_items", "product_id", {}),
    ("order_item_quantity", "ns_order_items", "quantity", {}),
    ("order_item_unit_price", "ns_order_items", "unit_price", {}),
    ("product_name", "ns_products", "name", {}),
    ("product_price", "ns_products", "price", {}),
    ("product_sku", "ns_products", "sku", {}),
    ("stock_quantity", "ns_products", "stock", {}),
    ("phone", "ns_customers", "phone", {}),
    ("email", "ns_customers", "email", {}),
    ("tracking_number", "ns_orders", "tracking_number", {}),
    ("payment_status", "ns_orders", "payment_status", {}),
    ("created_at", "ns_orders", "created_at", {}),
]


def setup_mapped_connection(business, **overrides):
    connection = make_connection(business, status="confirmed", db_engine="postgresql", **overrides)
    make_snapshot(connection, ns_schema())
    for concept, table, column, config in NS_MAPPINGS:
        make_mapping(connection, concept, table, column, config=config)
    return connection


@contextmanager
def try_symlink(target: Path, link: Path):
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        yield False
        return
    try:
        yield True
    finally:
        link.unlink(missing_ok=True)


def assert_raises_subprocess(exc):
    return isinstance(exc, subprocess.SubprocessError)
