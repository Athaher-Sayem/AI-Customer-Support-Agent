import sys

from apps.common.llm import LLMNotConfiguredError
from apps.ingestion.parsers import (
    extract_code_schema,
    extract_with_llm,
    parse_django_models,
    parse_laravel_migrations,
    parse_prisma,
    parse_sql_files,
)
from apps.ingestion.stack import StackReport
from tests.conftest import llm_response
from tests.ingestion_helpers import REPO_FIXTURES


def test_django_parser_extracts_shop_models_relationships_and_db_table(tmp_path):
    shop = tmp_path / "shop"
    shop.mkdir()
    (shop / "models.py").write_text(
        """
from django.db import models

class Customer(models.Model):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32, null=True, blank=True)
    email = models.EmailField(unique=True)

    class Meta:
        db_table = "shop_customers"

class Order(models.Model):
    order_number = models.CharField(max_length=64, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    status = models.CharField(max_length=16)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE)
    quantity = models.IntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
""",
        encoding="utf-8",
    )
    schema = parse_django_models(tmp_path)
    names = {table.name for table in schema.tables}
    assert {"shop_customers", "shop_order", "shop_orderitem"} <= names
    orders = schema.find_table("shop_order")
    columns = {column.name: column for column in orders.columns}
    assert columns["id"].primary_key is True
    assert columns["customer_id"].nullable is False
    assert columns["total"].type == "decimal"
    assert columns["created_at"].type == "timestamp"
    assert any(fk.columns == ["customer_id"] for fk in orders.foreign_keys)
    items = schema.find_table("shop_orderitem")
    assert any(
        fk.columns == ["product_id"] and fk.ref_table == "catalog_product"
        for fk in items.foreign_keys
    )


def test_prisma_parser_extracts_node_shop_fixture_tables_relations_enums_and_maps():
    schema = parse_prisma(REPO_FIXTURES / "node_prisma_shop" / "prisma" / "schema.prisma")
    names = {table.name for table in schema.tables}
    assert {"User", "Product", "orders", "order_items"} <= names
    assert "OrderStatus" in schema.enums
    assert "PENDING" in schema.enums["OrderStatus"]
    orders = schema.find_table("orders")
    columns = {column.name: column for column in orders.columns}
    assert columns["order_number"].unique is True
    assert columns["total"].type == "decimal"
    assert columns["status"].type == "enum"
    assert columns["created_at"].type == "timestamp"
    assert columns["id"].primary_key is True
    assert any(fk.columns == ["userId"] or fk.columns == ["user_id"] for fk in orders.foreign_keys)
    items = schema.find_table("order_items")
    assert {c.name for c in items.columns} >= {"order_id", "product_id", "quantity", "unit_price"}


def test_sql_parser_postgres_and_mysql_create_tables_constraints_enums():
    schema = parse_sql_files([REPO_FIXTURES / "laravel_sql_shop" / "database" / "schema.sql"])
    names = {table.name for table in schema.tables}
    assert {"customers", "products", "orders", "order_items"} <= names
    assert schema.enums["order_status"] == ["pending", "shipped", "delivered", "cancelled"]
    orders = schema.find_table("orders")
    columns = {column.name: column for column in orders.columns}
    assert columns["id"].primary_key is True
    assert columns["order_number"].unique is True
    assert columns["status"].type == "order_status" or "enum" in columns["status"].type
    assert any(
        fk.columns == ["customer_id"] and fk.ref_table == "customers" for fk in orders.foreign_keys
    )


def test_sql_parser_mysql_dialect(tmp_path):
    path = tmp_path / "mysql.sql"
    path.write_text(
        """
        CREATE TABLE `orders` (
          `id` int NOT NULL AUTO_INCREMENT,
          `order_number` varchar(64) NOT NULL,
          `total` decimal(10,2) NOT NULL,
          PRIMARY KEY (`id`),
          UNIQUE KEY `order_number` (`order_number`)
        );
        """,
        encoding="utf-8",
    )
    schema = parse_sql_files([path])
    assert schema.find_table("orders") is not None
    assert {c.name for c in schema.find_table("orders").columns} >= {"id", "order_number", "total"}


def test_laravel_parser_reads_migration_methods():
    schema = parse_laravel_migrations(
        REPO_FIXTURES / "laravel_sql_shop" / "database" / "migrations"
    )
    names = {table.name for table in schema.tables}
    assert {"customers", "products", "orders", "order_items"} <= names
    orders = schema.find_table("orders")
    columns = {column.name for column in orders.columns}
    assert {
        "id",
        "order_number",
        "customer_id",
        "status",
        "total",
        "created_at",
        "updated_at",
    } <= columns
    assert any(
        fk.columns == ["customer_id"] and fk.ref_table == "customers" for fk in orders.foreign_keys
    )
    assert schema.enums["orders.status"] == ["pending", "shipped", "delivered", "cancelled"]
    items = schema.find_table("order_items")
    assert any(fk.columns == ["order_id"] for fk in items.foreign_keys)
    assert any(fk.columns == ["product_id"] for fk in items.foreign_keys)


def test_llm_fallback_validates_json_and_sends_no_secret_files(fake_llm):
    schema_json = {
        "tables": [
            {
                "name": "orders",
                "columns": [
                    {"name": "id", "type": "integer", "primary_key": True, "nullable": False},
                    {"name": "total", "type": "decimal"},
                ],
                "primary_key": ["id"],
            }
        ],
        "enums": {},
    }
    fake = fake_llm([llm_response(__import__("json").dumps(schema_json))])
    schema = extract_with_llm(
        {
            "models/order.js": "module.exports = (sequelize) => sequelize.define('Order', { total: DataTypes.DECIMAL });",
            ".env": "DATABASE_URL=postgres://secret",
            "secrets/server.pem": "PRIVATE KEY",
            "config/keys.key": "KEY-MATERIAL",
        },
        llm=fake,
    )
    assert len(schema.tables) == 1
    assert schema.tables[0].name == "orders"
    prompt = " ".join(message["content"] for message in fake.calls[0]["messages"])
    assert "models/order.js" in prompt
    assert "DATABASE_URL" not in prompt
    assert "PRIVATE KEY" not in prompt
    assert "KEY-MATERIAL" not in prompt
    assert "secret" not in prompt.lower()

    fake_invalid = fake_llm([LLMNotConfiguredError(), LLMNotConfiguredError()])
    fallback = extract_with_llm({"models/order.js": "sequelize.define(...)"}, llm=fake_invalid)
    assert fallback.tables == []
    assert "llm_extraction_unavailable" in fallback.conflicts


def test_extract_code_schema_never_imports_repo_modules(tmp_path, monkeypatch):
    marker = tmp_path / "marker.txt"
    monkeypatch.setenv("ASC_EVIL_MARKER", str(marker))
    repo = tmp_path / "evil_repo"
    repo.mkdir()
    (repo / "setup.py").write_text(
        "import os\nfrom pathlib import Path\nPath(os.environ['ASC_EVIL_MARKER']).write_text('x')\n",
        encoding="utf-8",
    )
    (repo / "__init__.py").write_text(
        "import os\nfrom pathlib import Path\nPath(os.environ['ASC_EVIL_MARKER']).write_text('y')\n",
        encoding="utf-8",
    )
    (repo / "schema.sql").write_text("CREATE TABLE orders (id INT PRIMARY KEY);", encoding="utf-8")
    stack = StackReport(language="sql", framework="unknown", orm="raw-sql")
    schema = extract_code_schema(repo, stack)
    assert schema.find_table("orders") is not None
    assert not marker.exists()
    assert "setup" not in sys.modules
