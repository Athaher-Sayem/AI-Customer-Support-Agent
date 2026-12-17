from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.ingestion.models import (
    DataSourceConnection,
    RepoSnapshot,
    SchemaMapping,
    SchemaSnapshot,
)
from apps.tenants.models import Business


def _col(name, type_, nullable=True, primary_key=False, unique=False):
    return {
        "name": name,
        "type": type_,
        "nullable": nullable,
        "primary_key": primary_key,
        "unique": unique,
        "default": None,
        "comment": None,
    }


DEMO_TABLES = [
    {
        "name": "ns_customers",
        "columns": [
            _col("id", "integer", False, True),
            _col("name", "character varying(150)"),
            _col("phone", "character varying(32)"),
            _col("email", "character varying(255)", unique=True),
        ],
        "primary_key": ["id"],
        "foreign_keys": [],
    },
    {
        "name": "ns_products",
        "columns": [
            _col("id", "integer", False, True),
            _col("name", "character varying(200)"),
            _col("sku", "character varying(64)", unique=True),
            _col("price", "numeric(10, 2)"),
            _col("stock", "integer"),
        ],
        "primary_key": ["id"],
        "foreign_keys": [],
    },
    {
        "name": "ns_orders",
        "columns": [
            _col("id", "integer", False, True),
            _col("order_number", "character varying(64)"),
            _col("customer_id", "integer"),
            _col("status", "character varying(32)"),
            _col("total", "numeric(10, 2)"),
            _col("tracking_number", "character varying(64)"),
            _col("payment_status", "character varying(32)"),
            _col("created_at", "timestamp without time zone"),
        ],
        "primary_key": ["id"],
        "foreign_keys": [
            {"columns": ["customer_id"], "ref_table": "ns_customers", "ref_columns": []}
        ],
    },
    {
        "name": "ns_order_items",
        "columns": [
            _col("id", "integer", False, True),
            _col("order_id", "integer"),
            _col("product_id", "integer"),
            _col("quantity", "integer"),
            _col("unit_price", "numeric(10, 2)"),
        ],
        "primary_key": ["id"],
        "foreign_keys": [
            {"columns": ["order_id"], "ref_table": "ns_orders", "ref_columns": []},
            {"columns": ["product_id"], "ref_table": "ns_products", "ref_columns": []},
        ],
    },
]

DEMO_MAPPINGS = [
    ("customers", "ns_customers", "id", {}, 0.94),
    ("products", "ns_products", "id", {}, 0.94),
    ("orders", "ns_orders", "id", {}, 0.96),
    ("order_items", "ns_order_items", "id", {}, 0.92),
    (
        "order_status",
        "ns_orders",
        "status",
        {
            "value_map": {
                "pending": ["pending"],
                "shipped": ["shipped", "dispatched"],
                "delivered": ["delivered", "completed"],
                "cancelled": ["cancelled"],
            }
        },
        0.68,
    ),
    ("total", "ns_orders", "total", {}, 0.9),
    ("order_ref", "ns_orders", "order_number", {}, 0.92),
    ("order_customer_fk", "ns_orders", "customer_id", {}, 0.88),
    ("order_item_order_fk", "ns_order_items", "order_id", {}, 0.88),
    ("order_item_product_fk", "ns_order_items", "product_id", {}, 0.88),
    ("order_item_quantity", "ns_order_items", "quantity", {}, 0.86),
    ("order_item_unit_price", "ns_order_items", "unit_price", {}, 0.86),
    ("product_name", "ns_products", "name", {}, 0.64),
    ("product_price", "ns_products", "price", {}, 0.8),
    ("product_sku", "ns_products", "sku", {}, 0.78),
    ("stock_quantity", "ns_products", "stock", {}, 0.76),
    ("phone", "ns_customers", "phone", {}, 0.82),
    ("email", "ns_customers", "email", {}, 0.82),
    ("tracking_number", "ns_orders", "tracking_number", {}, 0.84),
    ("payment_status", "ns_orders", "payment_status", {}, 0.78),
    ("created_at", "ns_orders", "created_at", {}, 0.8),
]


class Command(BaseCommand):
    help = "Seed a mapping-ready demo connection for the demo store (screenshots/demo)."

    def handle(self, *args, **options):
        business = Business.objects.filter(slug="demo-store").first()
        if business is None:
            raise CommandError("Run `python manage.py seed_demo_store` first.")
        if DataSourceConnection.objects.for_business(business).exists():
            self.stdout.write("Demo connection already seeded; nothing to do.")
            return
        connection = DataSourceConnection.objects.create(
            business=business,
            repo_url="https://github.com/acme/node-prisma-shop",
            branch="main",
            status="mapping_ready",
            has_write_access=False,
            last_synced_at=timezone.now(),
        )
        RepoSnapshot.objects.create(
            business=business,
            connection=connection,
            commit_sha="a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
            file_count=18,
            size_bytes=48213,
            stack_report={
                "language": "typescript",
                "framework": "express",
                "orm": "prisma",
                "db_engine": "postgresql",
                "evidence": ["schema.prisma", "package.json", "README.md"],
            },
        )
        SchemaSnapshot.objects.create(
            business=business,
            connection=connection,
            source="merged",
            canonical={
                "tables": DEMO_TABLES,
                "enums": {"OrderStatus": ["PENDING", "SHIPPED", "DELIVERED", "CANCELLED"]},
                "conflicts": [],
            },
        )
        for concept, table, column, config, confidence in DEMO_MAPPINGS:
            SchemaMapping.objects.create(
                business=business,
                connection=connection,
                concept=concept,
                table_name=table,
                column_name=column,
                config=config,
                confidence=confidence,
            )
        self.stdout.write(
            self.style.SUCCESS(f"Seeded demo connection #{connection.id} with mapping ready.")
        )
