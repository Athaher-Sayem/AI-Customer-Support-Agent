import tempfile
from pathlib import Path

from django.utils import timezone

from . import clone as clone_module
from .docs_import import import_repo_docs
from .introspection import DbCredentials, introspect_database
from .mapping import propose_mapping
from .merge import merge_schemas, save_schema_snapshot
from .models import (
    DataSourceConnection,
    IngestionEvent,
    RepoSnapshot,
    SchemaMapping,
)
from .parsers import extract_code_schema
from .stack import detect_stack


def log_event(connection, step: str, message: str, level: str = "info"):
    return IngestionEvent.objects.create(
        business=connection.business,
        connection=connection,
        step=step,
        level=level,
        message=message[:1000],
    )


def connection_credentials(connection) -> DbCredentials:
    return DbCredentials(
        engine=connection.db_engine,
        host=connection.db_host,
        port=connection.db_port,
        name=connection.db_name,
        user=connection.db_user,
        password=connection.db_password,
        ssl_mode=connection.db_ssl_mode,
        schema=connection.db_schema or None,
    )


def repo_dir_for(connection_id: int) -> Path:
    return Path(tempfile.gettempdir()) / f"asc-repo-{connection_id}"


def _set_status(connection, status: str, **extra):
    connection.status = status
    fields = ["status", "updated_at"]
    for key, value in extra.items():
        setattr(connection, key, value)
        fields.append(key)
    connection.save(update_fields=fields)


def _sanitize(connection, message: str) -> str:
    for secret in (connection.repo_token, connection.db_password):
        if secret:
            message = message.replace(secret, "***")
    return message[:500]


def start_connection_pipeline(connection_id: int):
    connection = DataSourceConnection.objects.filter(pk=connection_id).first()
    if connection is None:
        return None
    _set_status(connection, "pending", error_message="")
    clone_module.cleanup_repo_dir(repo_dir_for(connection_id))
    from .tasks import run_connection_pipeline_task

    run_connection_pipeline_task.delay(connection_id)
    return connection


def run_pipeline(connection_id: int) -> str:
    connection = (
        DataSourceConnection.objects.select_related("business").filter(pk=connection_id).first()
    )
    if connection is None:
        return "missing"
    repo_dir = repo_dir_for(connection_id)
    try:
        _set_status(connection, "cloning", error_message="")
        clone_module.cleanup_repo_dir(repo_dir)
        stats = clone_module.clone_repo(
            connection.repo_url,
            connection.branch,
            repo_dir,
            token=connection.repo_token or None,
        )
        _set_status(connection, "detecting")
        stack = detect_stack(repo_dir)
        RepoSnapshot.objects.create(
            business=connection.business,
            connection=connection,
            commit_sha=stats.commit_sha,
            file_count=stats.file_count,
            size_bytes=stats.size_bytes,
            stack_report=stack.model_dump(),
        )
        log_event(
            connection, "clone", f"Cloned {stats.file_count} files ({stats.size_bytes} bytes)"
        )
        log_event(connection, "detect", f"Detected {stack.framework} / {stack.orm}")

        _set_status(connection, "extracting")
        code_schema = extract_code_schema(repo_dir, stack)
        save_schema_snapshot(connection, code_schema, "code")
        log_event(connection, "extract", f"Extracted {len(code_schema.tables)} tables from code")

        chunks = import_repo_docs(connection, repo_dir)
        log_event(connection, "docs", f"Imported repo docs ({chunks} chunks)")

        live_schema = None
        if connection.db_engine:
            _set_status(connection, "introspecting")
            result = introspect_database(connection_credentials(connection))
            live_schema = result.schema
            save_schema_snapshot(connection, live_schema, "live")
            connection.has_write_access = result.has_write_access
            connection.write_access_warning = result.warning
            connection.save(
                update_fields=["has_write_access", "write_access_warning", "updated_at"]
            )
            log_event(
                connection,
                "introspect",
                f"Introspected {len(live_schema.tables)} tables"
                + (" (write access warning)" if result.has_write_access else " (read-only)"),
            )

        _set_status(connection, "merging")
        merged = merge_schemas(code_schema, live_schema)
        save_schema_snapshot(connection, merged, "merged")
        log_event(connection, "merge", f"Merged schema with {len(merged.tables)} tables")

        _set_status(connection, "proposing")
        propose_mapping(connection, merged)
        count = (
            SchemaMapping.objects.for_business(connection.business)
            .filter(connection=connection)
            .count()
        )
        log_event(connection, "propose", f"Proposed {count} mappings")
        _set_status(connection, "mapping_ready", last_synced_at=timezone.now())
        return "mapping_ready"
    except Exception as exc:  # noqa: BLE001
        message = _sanitize(connection, str(exc) or exc.__class__.__name__)
        connection.status = "failed"
        connection.error_message = message
        connection.save(update_fields=["status", "error_message", "updated_at"])
        log_event(connection, "pipeline", message, level="error")
        return "failed"
    finally:
        clone_module.cleanup_repo_dir(repo_dir)
