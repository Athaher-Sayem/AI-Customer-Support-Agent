from dataclasses import dataclass

from django.conf import settings
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from .concepts import CanonicalColumn, CanonicalForeignKey, CanonicalSchema, CanonicalTable


@dataclass(frozen=True)
class DbCredentials:
    engine: str
    host: str = ""
    port: int | None = None
    name: str = ""
    user: str = ""
    password: str = ""
    ssl_mode: str = ""
    schema: str | None = None


@dataclass
class IntrospectionResult:
    schema: CanonicalSchema
    has_write_access: bool
    warning: str
    server_version: str


class IntrospectionError(Exception):
    pass


WRITE_WARNING = "This database user can modify data. Create a read-only user for this connection."


def build_sqlalchemy_url(creds: DbCredentials):
    if creds.engine == "sqlite":
        return URL.create(drivername="sqlite", database=creds.name)
    drivers = {
        "postgresql": "postgresql+psycopg",
        "mysql": "mysql+pymysql",
        "mariadb": "mysql+pymysql",
    }
    if creds.engine not in drivers:
        raise IntrospectionError(f"Unsupported database engine: {creds.engine}")
    query = {}
    if creds.engine == "postgresql" and creds.ssl_mode:
        query["sslmode"] = creds.ssl_mode
    return URL.create(
        drivername=drivers[creds.engine],
        username=creds.user,
        password=creds.password,
        host=creds.host,
        port=creds.port or (5432 if creds.engine == "postgresql" else 3306),
        database=creds.name,
        query=query,
    )


def _open_readonly_connection(engine, timeout_ms: int):
    connection = engine.connect()
    dialect = connection.dialect.name
    if dialect == "postgresql":
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text(f"SET LOCAL statement_timeout = {int(timeout_ms)}"))
    elif dialect in ("mysql", "mariadb"):
        connection.execute(text("SET SESSION TRANSACTION READ ONLY"))
        version = str(connection.execute(text("SELECT version()")).scalar() or "").lower()
        if "mariadb" in version:
            connection.execute(text(f"SET SESSION max_statement_time = {timeout_ms / 1000}"))
        else:
            connection.execute(text(f"SET SESSION MAX_EXECUTION_TIME = {int(timeout_ms)}"))
    elif dialect == "sqlite":
        connection.execute(text("PRAGMA query_only = ON"))
    return connection


def _has_write_access(connection, creds: DbCredentials) -> bool:
    dialect = connection.dialect.name
    if dialect == "postgresql":
        row = connection.execute(text("""
                SELECT EXISTS (
                  SELECT 1 FROM information_schema.tables t
                  WHERE t.table_schema NOT IN ('pg_catalog', 'information_schema')
                    AND (
                      has_table_privilege(current_user, format('%I.%I', t.table_schema, t.table_name), 'INSERT')
                      OR has_table_privilege(current_user, format('%I.%I', t.table_schema, t.table_name), 'UPDATE')
                      OR has_table_privilege(current_user, format('%I.%I', t.table_schema, t.table_name), 'DELETE')
                    )
                )
                """)).scalar()
        return bool(row)
    if dialect in ("mysql", "mariadb"):
        schema_name = creds.name
        table_row = connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.TABLE_PRIVILEGES "
                "WHERE TABLE_SCHEMA = :schema AND PRIVILEGE_TYPE IN ('INSERT','UPDATE','DELETE')"
            ),
            {"schema": schema_name},
        ).scalar()
        global_row = connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.USER_PRIVILEGES "
                "WHERE PRIVILEGE_TYPE IN ('INSERT','UPDATE','DELETE')"
            )
        ).scalar()
        return bool(table_row or global_row)
    return False


def introspect_database(
    creds: DbCredentials,
    *,
    timeout_ms: int | None = None,
    connect_timeout: int = 10,
) -> IntrospectionResult:
    timeout_ms = timeout_ms or int(settings.INGESTION_DB_STATEMENT_TIMEOUT_MS)
    url = build_sqlalchemy_url(creds)
    connect_args = {}
    if creds.engine != "sqlite":
        connect_args["connect_timeout"] = connect_timeout
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    try:
        connection = _open_readonly_connection(engine, timeout_ms)
        try:
            inspector = inspect(connection)
            server_version = str(connection.execute(text("SELECT version()")).scalar() or "")
            if creds.engine == "postgresql":
                schema_name = creds.schema or "public"
                table_names = inspector.get_table_names(schema=schema_name)
            elif creds.engine in ("mysql", "mariadb"):
                schema_name = creds.schema or creds.name
                table_names = inspector.get_table_names(schema=schema_name)
            else:
                schema_name = None
                table_names = inspector.get_table_names()
            tables: list[CanonicalTable] = []
            enums: dict[str, list[str]] = {}
            for table_name in sorted(table_names):
                pk_info = inspector.get_pk_constraint(table_name, schema=schema_name) or {}
                pk_columns = [c for c in (pk_info.get("constrained_columns") or [])]
                unique_columns: set[str] = set()
                for constraint in (
                    inspector.get_unique_constraints(table_name, schema=schema_name) or []
                ):
                    unique_columns.update(constraint.get("column_names") or [])
                for index in inspector.get_indexes(table_name, schema=schema_name) or []:
                    if index.get("unique"):
                        unique_columns.update(index.get("column_names") or [])
                columns = []
                for col in inspector.get_columns(table_name, schema=schema_name):
                    col_name = col["name"]
                    col_type = col.get("type")
                    type_name = str(col_type).lower() if col_type is not None else "text"
                    if type_name.startswith("enum"):
                        # PostgreSQL enum type values aren't needed for mapping; leave type as-is.
                        pass
                    columns.append(
                        CanonicalColumn(
                            name=col_name,
                            type=type_name,
                            nullable=bool(col.get("nullable", True)),
                            primary_key=col_name in pk_columns,
                            unique=col_name in unique_columns,
                            default=(
                                str(col.get("default"))[:80]
                                if col.get("default") is not None
                                else None
                            ),
                        )
                    )
                fks = []
                for fk in inspector.get_foreign_keys(table_name, schema=schema_name) or []:
                    constrained = fk.get("constrained_columns") or []
                    referred_cols = fk.get("referred_columns") or []
                    fks.append(
                        CanonicalForeignKey(
                            columns=list(constrained),
                            ref_table=fk.get("referred_table") or "",
                            ref_columns=list(referred_cols),
                        )
                    )
                tables.append(
                    CanonicalTable(
                        name=table_name,
                        columns=columns,
                        primary_key=pk_columns,
                        foreign_keys=fks,
                    )
                )
            has_write = _has_write_access(connection, creds)
            return IntrospectionResult(
                schema=CanonicalSchema(tables=tables, enums=enums),
                has_write_access=has_write,
                warning=WRITE_WARNING if has_write else "",
                server_version=server_version,
            )
        finally:
            connection.close()
    except IntrospectionError:
        raise
    except SQLAlchemyError as exc:
        message = str(exc)
        if creds.password:
            message = message.replace(creds.password, "***")
        raise IntrospectionError(f"Database introspection failed: {message[:300]}") from exc
    finally:
        engine.dispose()
