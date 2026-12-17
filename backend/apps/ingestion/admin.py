from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import (
    DataSourceConnection,
    IngestionEvent,
    RepoSnapshot,
    SchemaMapping,
    SchemaSnapshot,
)


class RepoSnapshotInline(TabularInline):
    model = RepoSnapshot
    extra = 0


class SchemaSnapshotInline(TabularInline):
    model = SchemaSnapshot
    extra = 0


class SchemaMappingInline(TabularInline):
    model = SchemaMapping
    extra = 0


@admin.register(DataSourceConnection)
class DataSourceConnectionAdmin(ModelAdmin):
    list_display = ("id", "business", "repo_url", "branch", "db_engine", "status", "updated_at")
    list_filter = ("status", "db_engine")
    search_fields = ("repo_url", "db_name", "business__name")
    exclude = ("repo_token", "db_password")
    readonly_fields = ("created_at", "updated_at")
    inlines = [RepoSnapshotInline, SchemaSnapshotInline, SchemaMappingInline]


@admin.register(IngestionEvent)
class IngestionEventAdmin(ModelAdmin):
    list_display = ("connection", "step", "level", "created_at")
    list_filter = ("level", "step")
    search_fields = ("message", "connection__repo_url")
