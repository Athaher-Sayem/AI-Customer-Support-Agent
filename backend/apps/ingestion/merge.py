from .concepts import (
    CanonicalSchema,
    CanonicalTable,
)
from .models import SchemaSnapshot


def merge_schemas(code: CanonicalSchema | None, live: CanonicalSchema | None) -> CanonicalSchema:
    code = code or CanonicalSchema()
    live = live or CanonicalSchema()
    conflicts: list[str] = []
    tables: dict[str, CanonicalTable] = {}
    for table in live.tables:
        tables[table.name.lower()] = CanonicalTable(
            name=table.name,
            columns=[column.model_copy(deep=True) for column in table.columns],
            primary_key=list(table.primary_key),
            foreign_keys=[fk.model_copy(deep=True) for fk in table.foreign_keys],
        )
    for table in code.tables:
        key = table.name.lower()
        if key not in tables:
            tables[key] = CanonicalTable(
                name=table.name,
                columns=[column.model_copy(deep=True) for column in table.columns],
                primary_key=list(table.primary_key),
                foreign_keys=[fk.model_copy(deep=True) for fk in table.foreign_keys],
            )
            continue
        current = tables[key]
        live_columns = {column.name.lower(): column for column in current.columns}
        for column in table.columns:
            col_key = column.name.lower()
            if col_key not in live_columns:
                current.columns.append(column.model_copy(deep=True))
            else:
                live_col = live_columns[col_key]
                if live_col.type.lower() != column.type.lower():
                    conflicts.append(
                        f"{table.name}.{column.name}: code {column.type} vs live {live_col.type} — using live"
                    )
        if not current.primary_key and table.primary_key:
            current.primary_key = list(table.primary_key)
        known_fks = {(tuple(fk.columns), fk.ref_table.lower()) for fk in current.foreign_keys}
        for fk in table.foreign_keys:
            signature = (tuple(fk.columns), fk.ref_table.lower())
            if signature not in known_fks:
                current.foreign_keys.append(fk.model_copy(deep=True))
    enums = {**code.enums, **live.enums}
    return CanonicalSchema(tables=list(tables.values()), enums=enums, conflicts=conflicts)


def save_schema_snapshot(connection, schema: CanonicalSchema, source: str = "merged"):
    return SchemaSnapshot.objects.create(
        business=connection.business,
        connection=connection,
        source=source,
        canonical=schema.model_dump(),
    )


def latest_merged_schema(connection) -> CanonicalSchema | None:
    snapshot = SchemaSnapshot.latest_for(connection)
    if snapshot is None:
        return None
    return CanonicalSchema.model_validate(snapshot.canonical or {})
