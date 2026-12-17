from pydantic import BaseModel, Field

REQUIRED_CONCEPTS = ["customers", "products", "orders", "order_items", "order_status", "total"]
OPTIONAL_CONCEPTS = [
    "tracking_number",
    "payment_status",
    "phone",
    "email",
    "created_at",
    "order_ref",
    "order_customer_fk",
    "product_name",
    "product_price",
    "product_sku",
    "order_item_order_fk",
    "order_item_product_fk",
    "order_item_quantity",
    "order_item_unit_price",
    "stock_quantity",
]
ALL_CONCEPTS = REQUIRED_CONCEPTS + OPTIONAL_CONCEPTS
CANONICAL_STATUSES = [
    "pending",
    "confirmed",
    "processing",
    "shipped",
    "out_for_delivery",
    "delivered",
    "cancelled",
    "returned",
    "refunded",
]


class CanonicalColumn(BaseModel):
    name: str
    type: str = "text"
    nullable: bool = True
    primary_key: bool = False
    unique: bool = False
    default: str | None = None
    comment: str | None = None


class CanonicalForeignKey(BaseModel):
    columns: list[str] = Field(default_factory=list)
    ref_table: str
    ref_columns: list[str] = Field(default_factory=list)


class CanonicalTable(BaseModel):
    name: str
    columns: list[CanonicalColumn] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)
    foreign_keys: list[CanonicalForeignKey] = Field(default_factory=list)


class CanonicalSchema(BaseModel):
    tables: list[CanonicalTable] = Field(default_factory=list)
    enums: dict[str, list[str]] = Field(default_factory=dict)
    conflicts: list[str] = Field(default_factory=list)

    def find_table(self, name: str) -> CanonicalTable | None:
        key = (name or "").lower()
        for table in self.tables:
            if table.name.lower() == key:
                return table
        return None

    def table_names(self) -> set[str]:
        return {table.name.lower() for table in self.tables}

    def column_names(self, table_name: str) -> set[str]:
        table = self.find_table(table_name)
        return {column.name.lower() for column in table.columns} if table else set()


class ProposedMapping(BaseModel):
    concept: str
    table_name: str
    column_name: str = ""
    config: dict = Field(default_factory=dict)
    confidence: float = 0.0
    rationale: str = ""


class MappingProposal(BaseModel):
    mappings: list[ProposedMapping] = Field(default_factory=list)


def validate_mapping(
    entries, schema: CanonicalSchema, *, require_required: bool = True
) -> list[str]:
    """Validate mapped concepts against the canonical schema allowlist."""
    errors = validate_mapping_entries(entries, schema)
    if require_required:
        present = {entry.concept for entry in entries}
        for concept in REQUIRED_CONCEPTS:
            if concept not in present:
                errors.append(f"{concept}: required concept is missing")
    return errors


def validate_mapping_entries(entries, schema: CanonicalSchema) -> list[str]:
    """Validate concept/table/column mappings against the schema allowlist."""
    errors: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        concept = entry.concept
        table_name = entry.table_name or ""
        column_name = entry.column_name or ""
        if concept not in ALL_CONCEPTS:
            errors.append(f"{concept}: unknown concept")
            continue
        if concept in seen:
            errors.append(f"{concept}: duplicated concept")
            continue
        seen.add(concept)
        table = schema.find_table(table_name)
        if table is None:
            errors.append(f"{concept}: table {table_name!r} is not in the schema")
            continue
        if column_name and column_name.lower() not in schema.column_names(table_name):
            errors.append(f"{concept}: column {column_name!r} is not in table {table_name!r}")
        if concept == "order_status" and isinstance(entry.config, dict):
            value_map = entry.config.get("value_map") or {}
            if isinstance(value_map, dict):
                for canonical in value_map:
                    if canonical not in CANONICAL_STATUSES:
                        errors.append(
                            f"order_status: unknown canonical status {canonical!r} in value_map"
                        )
    return errors
