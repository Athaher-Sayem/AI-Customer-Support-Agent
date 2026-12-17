from django.utils import timezone

from . import clone as clone_module
from .docs_import import import_repo_docs
from .introspection import introspect_database
from .merge import merge_schemas, save_schema_snapshot
from .models import DataSourceConnection, RepoSnapshot, SchemaMapping
from .parsers import extract_code_schema
from .pipeline import connection_credentials, log_event, repo_dir_for
from .stack import detect_stack


def flag_stale_mappings(connection, schema) -> list[str]:
    stale: list[str] = []
    for mapping in SchemaMapping.objects.for_business(connection.business).filter(
        connection=connection
    ):
        table = schema.find_table(mapping.table_name)
        missing = table is None
        if not missing and mapping.column_name:
            missing = mapping.column_name.lower() not in schema.column_names(mapping.table_name)
        if missing:
            if not mapping.needs_review:
                mapping.needs_review = True
                mapping.save(update_fields=["needs_review", "updated_at"])
            stale.append(mapping.concept)
    if stale:
        log_event(
            connection,
            "resync",
            f"Mappings need review: {', '.join(sorted(stale))}",
            level="warning",
        )
    return stale


def resync_connection(connection_id: int, *, clone_func=None) -> dict:
    clone_func = clone_func or clone_module.clone_repo
    connection = (
        DataSourceConnection.objects.select_related("business").filter(pk=connection_id).first()
    )
    if connection is None:
        return {"error": "missing"}
    repo_dir = repo_dir_for(connection_id)
    try:
        clone_module.cleanup_repo_dir(repo_dir)
        stats = clone_func(
            connection.repo_url,
            connection.branch,
            repo_dir,
            token=connection.repo_token or None,
        )
        previous = (
            RepoSnapshot.objects.filter(connection=connection)
            .order_by("-created_at", "-id")
            .first()
        )
        changed = previous is None or stats.commit_sha != previous.commit_sha
        stack = detect_stack(repo_dir)
        RepoSnapshot.objects.create(
            business=connection.business,
            connection=connection,
            commit_sha=stats.commit_sha,
            file_count=stats.file_count,
            size_bytes=stats.size_bytes,
            stack_report=stack.model_dump(),
        )
        code_schema = extract_code_schema(repo_dir, stack)
        save_schema_snapshot(connection, code_schema, "code")
        docs_chunks = import_repo_docs(connection, repo_dir) if changed else 0
        live_schema = None
        if connection.db_engine:
            result = introspect_database(connection_credentials(connection))
            live_schema = result.schema
            save_schema_snapshot(connection, live_schema, "live")
            connection.has_write_access = result.has_write_access
            connection.write_access_warning = result.warning
        merged = merge_schemas(code_schema, live_schema)
        save_schema_snapshot(connection, merged, "merged")
        stale = flag_stale_mappings(connection, merged)
        connection.last_synced_at = timezone.now()
        connection.save(
            update_fields=[
                "last_synced_at",
                "has_write_access",
                "write_access_warning",
                "updated_at",
            ]
        )
        log_event(
            connection,
            "resync",
            f"Resynced (changed={changed}, docs_chunks={docs_chunks}, stale={len(stale)})",
        )
        return {
            "changed": changed,
            "commit_sha": stats.commit_sha,
            "docs_chunks": docs_chunks,
            "stale_concepts": stale,
        }
    finally:
        clone_module.cleanup_repo_dir(repo_dir)
