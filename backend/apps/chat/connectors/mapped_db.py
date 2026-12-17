import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import Column, MetaData, Table, bindparam, create_engine, func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError

from apps.common.utils import normalize_bd_phone

from .base import (
    BaseConnector,
    ConnectorUnavailable,
    CustomerRef,
    MappingDriftError,
    OrderInfo,
    OrderItemInfo,
    ProductInfo,
)

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*$")
_ENGINE_CACHE: dict[int, object] = {}


def _require_identifier(name: str) -> str:
    if not name or not IDENTIFIER_RE.fullmatch(name):
        raise MappingDriftError(f"Unsafe identifier in mapping: {name!r}")
    return name


def _iso_datetime(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _to_decimal(value, *, required: bool = False, default: Decimal | None = None) -> Decimal | None:
    if value is None or value == "":
        if required:
            raise MappingDriftError("Order total is missing")
        return default
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        if required:
            raise MappingDriftError("Order total is not a number") from exc
        return default


def _to_int(value, default=None):
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(Decimal(str(value)))
        except (InvalidOperation, ValueError, TypeError):
            return default


def normalize_mapped_status(raw, config: dict | None = None) -> str:
    cleaned = str(raw or "").strip().lower().replace(" ", "_")
    value_map = (config or {}).get("value_map") or {}
    if isinstance(value_map, dict):
        for canonical, raws in value_map.items():
            items = raws if isinstance(raws, list) else [raws]
            for item in items:
                if str(item or "").strip().lower().replace(" ", "_") == cleaned and cleaned:
                    return str(canonical)
    return cleaned or "unknown"


@dataclass(frozen=True)
class _Mapped:
    concept: str
    table: str
    column: str
    config: dict


def get_engine(connection):
    cached = _ENGINE_CACHE.get(connection.id)
    if cached is not None:
        return cached
    from apps.ingestion.introspection import build_sqlalchemy_url
    from apps.ingestion.pipeline import connection_credentials

    url = build_sqlalchemy_url(connection_credentials(connection))
    engine = create_engine(url, pool_pre_ping=True)
    _ENGINE_CACHE[connection.id] = engine
    return engine


def dispose_engine(connection_id: int):
    engine = _ENGINE_CACHE.pop(connection_id, None)
    if engine is not None:
        engine.dispose()


class MappedDatabaseConnector(BaseConnector):
    """Read-only connector that only queries allowlisted confirmed mappings."""

    def __init__(self, business, connection, *, engine=None):
        from apps.ingestion.models import SchemaMapping

        self.business = business
        self.connection = connection
        self._external_engine = engine is not None
        self._engine = engine
        self._engine_resolved = engine is not None
        mappings: dict[str, _Mapped] = {}
        rows = SchemaMapping.objects.for_business(business).filter(
            connection=connection, confirmed=True
        )
        for row in rows:
            mappings[row.concept] = _Mapped(
                concept=row.concept,
                table=row.table_name,
                column=row.column_name or "",
                config=dict(row.config or {}),
            )
        self._mappings = mappings
        self._schema = self._load_schema()

    def _load_schema(self):
        from apps.ingestion.concepts import CanonicalSchema
        from apps.ingestion.models import SchemaSnapshot

        snapshot = (
            SchemaSnapshot.objects.filter(connection=self.connection, source="merged")
            .order_by("-created_at", "-id")
            .first()
        ) or SchemaSnapshot.latest_for(self.connection)
        if snapshot is None:
            return None
        return CanonicalSchema.model_validate(snapshot.canonical or {})

    def close(self):
        if self._external_engine or not self._engine_resolved:
            return
        engine = self._engine
        self._engine_resolved = False
        self._engine = None
        if engine is not None and _ENGINE_CACHE.get(self.connection.id) is engine:
            _ENGINE_CACHE.pop(self.connection.id, None)
            engine.dispose()

    @property
    def engine(self):
        if not self._engine_resolved:
            self._engine = get_engine(self.connection)
            self._engine_resolved = True
        return self._engine

    def _resolve(self, concept: str, *, required: bool = True) -> _Mapped | None:
        row = self._mappings.get(concept)
        if row is None:
            if required:
                raise MappingDriftError(f"Missing confirmed mapping for {concept}")
            return None
        if self._schema is None:
            raise MappingDriftError("No merged schema snapshot is available")
        table = self._schema.find_table(row.table)
        if table is None:
            raise MappingDriftError(f"Mapped table {row.table!r} is not in the schema allowlist")
        columns = {column.name.lower(): column.name for column in table.columns}
        column = ""
        if row.column:
            if row.column.lower() not in columns:
                raise MappingDriftError(
                    f"Mapped column {row.table}.{row.column} is not in the schema allowlist"
                )
            column = columns[row.column.lower()]
        return _Mapped(
            concept=concept,
            table=_require_identifier(table.name),
            column=_require_identifier(column) if column else "",
            config=row.config,
        )

    def _optional(self, concept: str) -> _Mapped | None:
        return self._resolve(concept, required=False)

    def _optional_column(self, concept: str) -> tuple[_Mapped | None, str | None]:
        mapped = self._optional(concept)
        if mapped is None or not mapped.column:
            return None, None
        return mapped, mapped.column

    @staticmethod
    def _table(mapped: _Mapped, extra_columns: list[str], pk: str | None = None) -> Table:
        columns: list[str] = []
        for column in [pk or mapped.column, *extra_columns]:
            if column and column not in columns:
                columns.append(column)
        return Table(
            mapped.table,
            MetaData(),
            *[Column(name) for name in columns],
        )

    def _column_type(self, mapped: _Mapped, column: str) -> str:
        table = self._schema.find_table(mapped.table)
        for item in table.columns:
            if item.name.lower() == column.lower():
                return item.type.lower()
        return ""

    def _pk_and_table(self, mapped: _Mapped, extra: list[str]) -> tuple[Table, str]:
        table = self._schema.find_table(mapped.table)
        pk = mapped.column or (table.primary_key[0] if table.primary_key else "id")
        columns = {column.name.lower() for column in table.columns}
        if pk.lower() not in columns:
            raise MappingDriftError(
                f"Primary key column {mapped.table}.{pk} is missing from schema"
            )
        return self._table(mapped, extra, pk=pk), pk

    def _run(self, fn):
        engine = self.engine
        try:
            with engine.connect() as connection:
                transaction = connection.begin()
                try:
                    dialect = connection.dialect.name
                    if dialect == "postgresql":
                        connection.execute(text("SET TRANSACTION READ ONLY"))
                        connection.execute(
                            text(
                                "SET LOCAL statement_timeout = "
                                f"{int(self._statement_timeout_ms())}"
                            )
                        )
                    elif dialect in ("mysql", "mariadb"):
                        connection.execute(text("SET SESSION TRANSACTION READ ONLY"))
                        connection.execute(
                            text(
                                "SET SESSION MAX_EXECUTION_TIME = "
                                f"{int(self._statement_timeout_ms())}"
                            )
                        )
                    elif dialect == "sqlite":
                        connection.execute(text("PRAGMA query_only = ON"))
                    return fn(connection)
                finally:
                    transaction.rollback()
        except (MappingDriftError, ConnectorUnavailable):
            raise
        except SQLAlchemyError as exc:
            raise ConnectorUnavailable("The store data source is unavailable right now.") from exc

    @staticmethod
    def _statement_timeout_ms() -> int:
        from django.conf import settings

        return int(getattr(settings, "INGESTION_DB_STATEMENT_TIMEOUT_MS", 5000))

    def get_order(self, order_ref: str) -> OrderInfo | None:
        cleaned = str(order_ref or "").strip()
        if not cleaned:
            return None
        orders = self._resolve("orders")
        order_ref_m = self._resolve("order_ref")
        status_m = self._resolve("order_status")
        total_m = self._resolve("total")
        tracking_m, _ = self._optional_column("tracking_number")
        payment_m, _ = self._optional_column("payment_status")
        created_m, _ = self._optional_column("created_at")
        customer_fk = self._optional("order_customer_fk")

        extra = [order_ref_m.column, status_m.column, total_m.column]
        for mapped in (tracking_m, payment_m, created_m):
            if mapped is not None:
                extra.append(mapped.column)
        if customer_fk is not None and customer_fk.column:
            extra.append(customer_fk.column)
        table, pk_col = self._pk_and_table(orders, extra)

        def query(connection):
            stmt = (
                select(table).where(table.c[order_ref_m.column] == bindparam("order_ref")).limit(1)
            )
            row = connection.execute(stmt, {"order_ref": cleaned}).mappings().first()
            if row is None:
                return None
            return self._row_to_order(connection, row, pk_col, order_ref_m.column)

        return self._run(query)

    def _customer_for_fk(self, connection, fk_value) -> tuple[str, str]:
        if fk_value is None:
            return "", ""
        customers = self._optional("customers")
        if customers is None or not customers.column:
            return "", ""
        phone_m, _ = self._optional_column("phone")
        email_m, _ = self._optional_column("email")
        extra = []
        for mapped in (phone_m, email_m):
            if mapped is not None:
                extra.append(mapped.column)
        if not extra:
            return "", ""
        table, pk_col = self._pk_and_table(customers, extra)
        row = (
            connection.execute(
                select(table).where(table.c[pk_col] == bindparam("fk")).limit(1),
                {"fk": fk_value},
            )
            .mappings()
            .first()
        )
        if row is None:
            return "", ""
        phone = str(row.get(phone_m.column) or "") if phone_m is not None else ""
        email = str(row.get(email_m.column) or "") if email_m is not None else ""
        return phone, email

    def _items_for_order(self, connection, order_pk) -> list[OrderItemInfo]:
        if order_pk is None:
            return []
        items_m = self._optional("order_items")
        fk_m = self._optional("order_item_order_fk")
        if items_m is None or not items_m.column or fk_m is None or not fk_m.column:
            return []
        quantity_m, _ = self._optional_column("order_item_quantity")
        price_m, _ = self._optional_column("order_item_unit_price")
        product_fk_m = self._optional("order_item_product_fk")
        extra = [fk_m.column]
        for mapped in (quantity_m, price_m):
            if mapped is not None:
                extra.append(mapped.column)
        if product_fk_m is not None and product_fk_m.column:
            extra.append(product_fk_m.column)
        table, pk_col = self._pk_and_table(items_m, extra)
        rows = list(
            connection.execute(
                select(table).where(table.c[fk_m.column] == bindparam("order_id")).limit(50),
                {"order_id": order_pk},
            ).mappings()
        )
        refs = []
        if product_fk_m is not None and product_fk_m.column:
            refs = [
                row.get(product_fk_m.column)
                for row in rows
                if row.get(product_fk_m.column) is not None
            ]
        product_names = self._product_names(connection, refs)
        items: list[OrderItemInfo] = []
        for row in rows:
            quantity = _to_int(row.get(quantity_m.column), 1) if quantity_m is not None else 1
            unit_price = (
                _to_decimal(row.get(price_m.column), default=Decimal("0"))
                if price_m is not None
                else Decimal("0")
            )
            ref_value = row.get(product_fk_m.column) if product_fk_m is not None else None
            product_name = product_names.get(str(ref_value), "") if ref_value is not None else ""
            items.append(
                OrderItemInfo(
                    product_name=product_name,
                    variant_label="",
                    quantity=quantity,
                    unit_price=unit_price,
                    line_total=unit_price * quantity,
                )
            )
        return items

    def _product_names(self, connection, refs: list) -> dict[str, str]:
        if not refs:
            return {}
        products = self._optional("products")
        name_m, _ = self._optional_column("product_name")
        if products is None or not products.column or name_m is None:
            return {}
        table, pk_col = self._pk_and_table(products, [name_m.column])
        rows = connection.execute(
            select(table).where(table.c[pk_col].in_(bindparam("refs", expanding=True))),
            {"refs": list(dict.fromkeys(refs))[:50]},
        ).mappings()
        return {str(row[pk_col]): str(row.get(name_m.column) or "") for row in rows}

    def _row_to_order(
        self, connection, row, pk_col: str, order_ref_col: str, *, require_total: bool = True
    ) -> OrderInfo | None:
        status_m = self._resolve("order_status")
        total_m = self._resolve("total")
        tracking_m, _ = self._optional_column("tracking_number")
        payment_m, _ = self._optional_column("payment_status")
        created_m, _ = self._optional_column("created_at")
        customer_fk = self._optional("order_customer_fk")

        order_pk = row.get(pk_col)
        status = normalize_mapped_status(row.get(status_m.column), status_m.config)
        total = _to_decimal(row.get(total_m.column), required=require_total)
        if total is None:
            return None
        tracking = (
            str(row.get(tracking_m.column))
            if tracking_m is not None and row.get(tracking_m.column) is not None
            else None
        )
        payment_status = (
            str(row.get(payment_m.column))
            if payment_m is not None and row.get(payment_m.column) is not None
            else "unknown"
        )
        placed_at = _iso_datetime(row.get(created_m.column)) if created_m is not None else None
        phone, email = ("", "")
        if customer_fk is not None and customer_fk.column:
            phone, email = self._customer_for_fk(connection, row.get(customer_fk.column))
        items = self._items_for_order(connection, order_pk)
        return OrderInfo(
            order_ref=str(row.get(order_ref_col) or ""),
            status=status,
            payment_status=payment_status,
            total=total,
            currency="BDT",
            items=items,
            courier_name=None,
            tracking_number=tracking,
            estimated_delivery=None,
            placed_at=placed_at,
            customer_phone=phone,
            customer_email=email,
        )

    def list_recent_orders(self, customer: CustomerRef) -> list[OrderInfo]:
        customers = self._resolve("customers")
        fk = self._resolve("order_customer_fk")
        orders = self._resolve("orders")
        order_ref_m = self._resolve("order_ref")
        status_m = self._resolve("order_status")
        total_m = self._resolve("total")
        phone_m, _ = self._optional_column("phone")
        email_m, _ = self._optional_column("email")
        extra = [mapped.column for mapped in (phone_m, email_m) if mapped is not None]
        customer_table, customer_pk = self._pk_and_table(customers, extra)

        target_phone = normalize_bd_phone(customer.phone or "")
        target_email = (customer.email or "").strip().lower()
        if not target_phone and not target_email:
            return []

        def query(connection):
            rows = list(connection.execute(select(customer_table).limit(2000)).mappings())
            matched: list = []
            for row in rows:
                if target_phone:
                    stored = normalize_bd_phone(
                        str(row.get(phone_m.column) or "") if phone_m is not None else ""
                    )
                    if len(stored) >= 10 and stored[-11:] == target_phone[-11:]:
                        matched.append(row[customer_pk])
                        continue
                if target_email:
                    stored_email = (
                        str(row.get(email_m.column) or "").strip().lower()
                        if email_m is not None
                        else ""
                    )
                    if stored_email and stored_email == target_email:
                        matched.append(row[customer_pk])
            if not matched:
                return []

            extra_cols = [order_ref_m.column, status_m.column, total_m.column, fk.column]
            created_col = None
            for concept in ("tracking_number", "payment_status", "created_at"):
                mapped, _ = self._optional_column(concept)
                if mapped is not None:
                    extra_cols.append(mapped.column)
                    if concept == "created_at":
                        created_col = mapped.column
            order_table, order_pk = self._pk_and_table(orders, extra_cols)
            stmt = (
                select(order_table)
                .where(order_table.c[fk.column].in_(bindparam("customer_ids", expanding=True)))
                .order_by(
                    order_table.c[created_col].desc()
                    if created_col
                    else order_table.c[order_pk].desc()
                )
                .limit(5)
            )
            order_rows = list(connection.execute(stmt, {"customer_ids": matched[:500]}).mappings())
            orders_out: list[OrderInfo] = []
            for row in order_rows:
                order = self._row_to_order(
                    connection,
                    row,
                    order_pk,
                    order_ref_m.column,
                    require_total=False,
                )
                if order is not None:
                    orders_out.append(order)
            return orders_out

        return self._run(query)

    def _product_info_from_row(self, row, pk_col: str) -> ProductInfo:
        name_m, _ = self._optional_column("product_name")
        price_m, _ = self._optional_column("product_price")
        sku_m, _ = self._optional_column("product_sku")
        stock_m, _ = self._optional_column("stock_quantity")
        name = str(row.get(name_m.column) or "") if name_m is not None else ""
        price = _to_decimal(row.get(price_m.column)) if price_m is not None else None
        sku = row.get(sku_m.column) if sku_m is not None else None
        stock = _to_int(row.get(stock_m.column)) if stock_m is not None else None
        return ProductInfo(
            ref=str(sku) if sku not in (None, "") else str(row.get(pk_col) or ""),
            name=name,
            name_bn=name,
            price=price,
            stock=stock,
            in_stock=(stock > 0) if stock is not None else None,
        )

    def _product_select(self, *, require_name: bool):
        products = self._resolve("products")
        name_m = self._resolve("product_name") if require_name else self._optional("product_name")
        price_m, _ = self._optional_column("product_price")
        sku_m, _ = self._optional_column("product_sku")
        stock_m, _ = self._optional_column("stock_quantity")
        extra = []
        if name_m is not None and name_m.column:
            extra.append(name_m.column)
        for mapped in (price_m, sku_m, stock_m):
            if mapped is not None:
                extra.append(mapped.column)
        table, pk_col = self._pk_and_table(products, extra)
        return table, pk_col, name_m, sku_m, products

    def search_products(self, query: str) -> list[ProductInfo]:
        cleaned = str(query or "").strip()
        if not cleaned:
            return []
        table, pk_col, name_m, _, _ = self._product_select(require_name=True)

        def run(connection):
            stmt = (
                select(table)
                .where(func.lower(table.c[name_m.column]).like(bindparam("q")))
                .limit(5)
            )
            rows = connection.execute(stmt, {"q": f"%{cleaned.lower()}%"}).mappings()
            return [self._product_info_from_row(row, pk_col) for row in rows]

        return self._run(run)

    def get_product(self, ref: str) -> ProductInfo | None:
        cleaned = str(ref or "").strip()
        if not cleaned:
            return None
        table, pk_col, _, sku_m, products = self._product_select(require_name=False)

        def run(connection):
            conditions = []
            params = {}
            if sku_m is not None:
                conditions.append(func.lower(table.c[sku_m.column]) == bindparam("sku"))
                params["sku"] = cleaned.lower()
            if cleaned.isdigit():
                pk_type = self._column_type(products, pk_col)
                conditions.append(table.c[pk_col] == bindparam("pk"))
                params["pk"] = int(cleaned) if "int" in pk_type else cleaned
            if not conditions:
                return None
            stmt = select(table).where(or_(*conditions)).limit(1)
            row = connection.execute(stmt, params).mappings().first()
            return self._product_info_from_row(row, pk_col) if row is not None else None

        return self._run(run)

    def check_stock(self, ref: str) -> ProductInfo | None:
        return self.get_product(ref)
