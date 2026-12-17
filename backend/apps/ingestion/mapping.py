import json

from django.db import transaction
from pydantic import ValidationError

from apps.common import llm as llm_module

from .concepts import (
    ALL_CONCEPTS,
    CANONICAL_STATUSES,
    REQUIRED_CONCEPTS,
    CanonicalSchema,
    MappingProposal,
    ProposedMapping,
    validate_mapping_entries,
)
from .models import IngestionEvent, SchemaMapping

STATUS_SYNONYMS = {
    "delivered": ["completed", "complete", "done", "fulfilled"],
    "shipped": ["dispatched", "sent", "in_transit"],
    "cancelled": ["canceled", "void"],
    "out_for_delivery": ["out-for-delivery", "out_for_delivery", "on_the_way"],
    "processing": ["in_progress", "preparing"],
    "confirmed": ["accepted", "approved"],
}


def schema_summary(schema: CanonicalSchema) -> str:
    lines = []
    for table in schema.tables:
        columns = ", ".join(
            f"{column.name}:{column.type}{'' if column.nullable else '!'}"
            + ("*" if column.primary_key else "")
            for column in table.columns
        )
        fks = "; ".join(f"{','.join(fk.columns)}->{fk.ref_table}" for fk in table.foreign_keys)
        lines.append(f"TABLE {table.name}: {columns}" + (f" | FKs: {fks}" if fks else ""))
    if schema.enums:
        lines.append("ENUMS: " + json.dumps(schema.enums, ensure_ascii=False))
    return "\n".join(lines)


def _columns_for(schema: CanonicalSchema, table_name: str) -> dict[str, str]:
    table = schema.find_table(table_name)
    return {column.name.lower(): column.name for column in table.columns} if table else {}


def _find_column(columns: dict[str, str], candidates: list[str]) -> str | None:
    for candidate in candidates:
        if candidate.lower() in columns:
            return columns[candidate.lower()]
    return None


def _heuristic_proposals(schema: CanonicalSchema) -> dict[str, ProposedMapping]:
    tables = {table.name.lower(): table for table in schema.tables}
    orders = next(
        (
            t
            for k, t in tables.items()
            if "order" in k and "item" not in k and "status" not in k and "sequence" not in k
        ),
        None,
    )
    customers = next(
        (t for k, t in tables.items() if "customer" in k or k == "users" or k == "user"), None
    )
    products = next((t for k, t in tables.items() if "product" in k), None)
    order_items = next(
        (
            t
            for k, t in tables.items()
            if ("order" in k and "item" in k) or "orderline" in k or k == "order_lines"
        ),
        None,
    )

    proposals: dict[str, ProposedMapping] = {}
    for concept, table in [
        ("customers", customers),
        ("products", products),
        ("orders", orders),
        ("order_items", order_items),
    ]:
        if table is None:
            continue
        pk = (
            table.primary_key[0]
            if table.primary_key
            else (table.columns[0].name if table.columns else "id")
        )
        proposals[concept] = ProposedMapping(
            concept=concept, table_name=table.name, column_name=pk, confidence=0.4
        )

    if orders is not None:
        cols = _columns_for(schema, orders.name)
        status_col = _find_column(cols, ["status", "order_status", "state"])
        if status_col:
            proposals["order_status"] = ProposedMapping(
                concept="order_status",
                table_name=orders.name,
                column_name=status_col,
                confidence=0.4,
                config={
                    "value_map": {
                        status: list(values) for status, values in STATUS_SYNONYMS.items()
                    }
                },
            )
        total_col = _find_column(cols, ["total", "total_amount", "grand_total", "amount"])
        if total_col:
            proposals["total"] = ProposedMapping(
                concept="total", table_name=orders.name, column_name=total_col, confidence=0.4
            )
        for concept, candidates in [
            ("tracking_number", ["tracking_number", "tracking_no", "tracking", "awb"]),
            ("payment_status", ["payment_status", "payment_state"]),
            ("created_at", ["created_at", "created", "order_date", "ordered_at"]),
        ]:
            col = _find_column(cols, candidates)
            if col:
                proposals[concept] = ProposedMapping(
                    concept=concept, table_name=orders.name, column_name=col, confidence=0.35
                )
        ref_col = _find_column(
            cols, ["order_number", "order_no", "number", "code", "reference", "order_ref"]
        )
        if ref_col:
            proposals["order_ref"] = ProposedMapping(
                concept="order_ref", table_name=orders.name, column_name=ref_col, confidence=0.4
            )
        if customers is not None:
            fk_col = None
            for fk in orders.foreign_keys:
                if fk.ref_table.lower() == customers.name.lower() and fk.columns:
                    fk_col = fk.columns[0]
                    break
            fk_col = fk_col or _find_column(cols, ["customer_id", "user_id"])
            if fk_col:
                proposals["order_customer_fk"] = ProposedMapping(
                    concept="order_customer_fk",
                    table_name=orders.name,
                    column_name=fk_col,
                    confidence=0.4,
                )
    if customers is not None:
        cols = _columns_for(schema, customers.name)
        for concept, candidates in [
            ("phone", ["phone", "phone_number", "mobile", "contact_phone"]),
            ("email", ["email", "email_address"]),
        ]:
            col = _find_column(cols, candidates)
            if col:
                proposals[concept] = ProposedMapping(
                    concept=concept, table_name=customers.name, column_name=col, confidence=0.4
                )
    if products is not None:
        cols = _columns_for(schema, products.name)
        for concept, candidates in [
            ("product_name", ["name", "title", "product_name"]),
            ("product_price", ["price", "unit_price", "sale_price"]),
            ("product_sku", ["sku", "code", "product_code"]),
            ("stock_quantity", ["stock", "stock_quantity", "quantity", "inventory"]),
        ]:
            col = _find_column(cols, candidates)
            if col:
                proposals[concept] = ProposedMapping(
                    concept=concept, table_name=products.name, column_name=col, confidence=0.4
                )
    if order_items is not None:
        cols = _columns_for(schema, order_items.name)
        for concept, candidates in [
            ("order_item_quantity", ["quantity", "qty"]),
            ("order_item_unit_price", ["unit_price", "price", "line_price", "amount"]),
        ]:
            col = _find_column(cols, candidates)
            if col:
                proposals[concept] = ProposedMapping(
                    concept=concept, table_name=order_items.name, column_name=col, confidence=0.4
                )
        for concept, target_table, fallback_cols in [
            ("order_item_order_fk", orders, ["order_id"]),
            ("order_item_product_fk", products, ["product_id"]),
        ]:
            if target_table is None:
                continue
            fk_col = None
            for fk in order_items.foreign_keys:
                if fk.ref_table.lower() == target_table.name.lower() and fk.columns:
                    fk_col = fk.columns[0]
                    break
            fk_col = fk_col or _find_column(cols, fallback_cols)
            if fk_col:
                proposals[concept] = ProposedMapping(
                    concept=concept,
                    table_name=order_items.name,
                    column_name=fk_col,
                    confidence=0.4,
                )
    return proposals


def _llm_proposals(schema: CanonicalSchema, llm=None) -> list[ProposedMapping]:
    summary = schema_summary(schema)
    prompt = (
        "Map canonical commerce concepts to the database schema below. Concepts: "
        f"{', '.join(ALL_CONCEPTS)}. Required: {', '.join(REQUIRED_CONCEPTS)}. "
        "For order_status put a value_map from canonical statuses "
        f"({', '.join(CANONICAL_STATUSES)}) to raw database values in config. "
        "Use only tables and columns that exist in the schema. Return JSON matching MappingProposal.\n\n"
        f"SCHEMA:\n{summary}"
    )
    if llm is None:
        llm = llm_module.get_llm_client(session_id="asc-ingestion-mapping")
    response = llm.chat(
        [
            {"role": "system", "content": "Return ONLY JSON matching the provided schema."},
            {"role": "user", "content": prompt},
        ],
        json_schema=MappingProposal,
    )
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, MappingProposal):
        return parsed.mappings
    try:
        return MappingProposal.model_validate_json(response.content or "").mappings
    except (ValidationError, ValueError):
        return []


def propose_mapping(connection, schema: CanonicalSchema, llm=None) -> list[SchemaMapping]:
    heuristic = _heuristic_proposals(schema)
    llm_entries: list[ProposedMapping] = []
    llm_available = True
    try:
        llm_entries = _llm_proposals(schema, llm)
    except Exception:  # noqa: BLE001 - heuristic fallback
        llm_available = False
        llm_entries = []
    if not llm_available:
        IngestionEvent.objects.create(
            business=connection.business,
            connection=connection,
            step="propose",
            level="warning",
            message="LLM mapping unavailable; using low-confidence name heuristics.",
        )
    combined: dict[str, ProposedMapping] = dict(heuristic)
    if llm_entries:
        errors = validate_mapping_entries(llm_entries, schema)
        invalid_concepts: set[str] = set()
        for error in errors:
            invalid_concepts.add(error.split(":", 1)[0])
        for entry in llm_entries:
            if entry.concept in invalid_concepts or entry.concept not in ALL_CONCEPTS:
                continue
            confidence = max(0.0, min(float(entry.confidence), 1.0))
            combined[entry.concept] = ProposedMapping(
                concept=entry.concept,
                table_name=entry.table_name,
                column_name=entry.column_name or "",
                config=entry.config or {},
                confidence=confidence,
                rationale=entry.rationale,
            )
    saved: list[SchemaMapping] = []
    with transaction.atomic():
        for concept, proposal in combined.items():
            mapping, _ = SchemaMapping.objects.update_or_create(
                connection=connection,
                concept=concept,
                defaults={
                    "business": connection.business,
                    "table_name": proposal.table_name,
                    "column_name": proposal.column_name,
                    "config": proposal.config or {},
                    "confidence": proposal.confidence,
                    "needs_review": False,
                },
            )
            saved.append(mapping)
    return saved
