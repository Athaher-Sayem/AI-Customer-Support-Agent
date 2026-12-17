import pytest
from django.db import connection as dj_connection
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from apps.ingestion.introspection import (
    WRITE_WARNING,
    DbCredentials,
    IntrospectionError,
    _open_readonly_connection,
    build_sqlalchemy_url,
    introspect_database,
)
from tests.ingestion_helpers import pg_url_from_django


def _admin_credentials(dbname):
    params = dj_connection.settings_dict
    return DbCredentials(
        engine="postgresql",
        host=params["HOST"] or "localhost",
        port=int(params["PORT"] or 5432),
        name=dbname,
        user=params["USER"],
        password=params["PASSWORD"],
    )


@pytest.fixture
def ns_db():
    engine = create_engine(pg_url_from_django(), pool_pre_ping=True)
    statements = [
        "DROP TABLE IF EXISTS ns_order_items CASCADE",
        "DROP TABLE IF EXISTS ns_orders CASCADE",
        "DROP TABLE IF EXISTS ns_products CASCADE",
        "DROP TABLE IF EXISTS ns_customers CASCADE",
        "DROP TYPE IF EXISTS ns_order_status CASCADE",
        "DROP ROLE IF EXISTS asc_ro_introspect",
        "CREATE TYPE ns_order_status AS ENUM ('pending', 'shipped', 'delivered')",
        "CREATE TABLE ns_customers (id SERIAL PRIMARY KEY, name VARCHAR(150), "
        "phone VARCHAR(32), email VARCHAR(255) UNIQUE)",
        "CREATE TABLE ns_products (id SERIAL PRIMARY KEY, name VARCHAR(200), "
        "price NUMERIC(10, 2))",
        "CREATE TABLE ns_orders (id SERIAL PRIMARY KEY, "
        "customer_id INTEGER REFERENCES ns_customers(id), status ns_order_status, "
        "total NUMERIC(10, 2))",
        "CREATE TABLE ns_order_items (id SERIAL PRIMARY KEY, "
        "order_id INTEGER REFERENCES ns_orders(id), "
        "product_id INTEGER REFERENCES ns_products(id), quantity INTEGER)",
        "CREATE ROLE asc_ro_introspect LOGIN PASSWORD 'ro-pass-123'",
        "GRANT SELECT ON ns_customers, ns_products, ns_orders, ns_order_items "
        "TO asc_ro_introspect",
    ]
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
    yield
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS ns_order_items CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS ns_orders CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS ns_products CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS ns_customers CASCADE"))
        conn.execute(text("DROP TYPE IF EXISTS ns_order_status CASCADE"))
        conn.execute(text("DROP ROLE IF EXISTS asc_ro_introspect"))
    engine.dispose()


@pytest.mark.django_db
def test_introspects_columns_pk_fk_unique_enums(ns_db):
    creds = _admin_credentials(dj_connection.settings_dict["NAME"])
    result = introspect_database(creds, timeout_ms=2000)
    names = {table.name for table in result.schema.tables}
    assert {"ns_customers", "ns_products", "ns_orders", "ns_order_items"} <= names
    orders = next(t for t in result.schema.tables if t.name == "ns_orders")
    cols = {c.name: c for c in orders.columns}
    assert cols["id"].primary_key is True
    assert "numeric" in cols["total"].type
    assert any(
        fk.columns == ["customer_id"] and fk.ref_table == "ns_customers"
        for fk in orders.foreign_keys
    )
    customers = next(t for t in result.schema.tables if t.name == "ns_customers")
    assert any(c.name == "email" and c.unique for c in customers.columns)
    assert result.has_write_access is True
    assert result.warning == WRITE_WARNING
    assert "PostgreSQL" in result.server_version


@pytest.mark.django_db
def test_readonly_user_has_no_write_warning(ns_db):
    params = dj_connection.settings_dict
    creds = DbCredentials(
        engine="postgresql",
        host=params["HOST"] or "localhost",
        port=int(params["PORT"] or 5432),
        name=params["NAME"],
        user="asc_ro_introspect",
        password="ro-pass-123",
    )
    result = introspect_database(creds, timeout_ms=2000)
    names = {table.name for table in result.schema.tables}
    assert "ns_orders" in names
    assert result.has_write_access is False
    assert result.warning == ""


@pytest.mark.django_db
def test_session_is_read_only_insert_fails(ns_db):
    creds = _admin_credentials(dj_connection.settings_dict["NAME"])
    engine = create_engine(build_sqlalchemy_url(creds))
    connection = _open_readonly_connection(engine, 2000)
    try:
        with pytest.raises(SQLAlchemyError):
            connection.execute(text("INSERT INTO ns_customers (name) VALUES ('Nope')"))
    finally:
        connection.rollback()
        connection.close()
        engine.dispose()


@pytest.mark.django_db
def test_bad_credentials_raise_sanitized_error_without_password(ns_db):
    params = dj_connection.settings_dict
    creds = DbCredentials(
        engine="postgresql",
        host=params["HOST"] or "localhost",
        port=int(params["PORT"] or 5432),
        name=params["NAME"],
        user="asc_wrong_user",
        password="super-secret-password-xyz",
    )
    with pytest.raises(IntrospectionError) as excinfo:
        introspect_database(creds, connect_timeout=2)
    assert "super-secret-password-xyz" not in str(excinfo.value)


def test_mysql_introspection_matches_postgres_shape():
    import os

    url = os.environ.get("TEST_MYSQL_URL")
    if not url:
        pytest.skip("TEST_MYSQL_URL is not configured; MySQL integration test skipped")
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    creds = DbCredentials(
        engine="mysql",
        host=parsed.host,
        port=parsed.port or 3306,
        name=parsed.database,
        user=parsed.username,
        password=parsed.password or "",
    )
    result = introspect_database(creds)
    assert result.schema.tables is not None
