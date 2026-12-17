from rest_framework import serializers

from .clone import InvalidRepoURL, validate_repo_url
from .models import DataSourceConnection, IngestionEvent, RepoSnapshot, SchemaMapping


class ConnectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataSourceConnection
        fields = [
            "id",
            "repo_url",
            "branch",
            "db_engine",
            "db_host",
            "db_port",
            "db_name",
            "db_user",
            "db_schema",
            "db_ssl_mode",
            "status",
            "error_message",
            "has_write_access",
            "write_access_warning",
            "last_synced_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MappingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchemaMapping
        fields = [
            "concept",
            "table_name",
            "column_name",
            "config",
            "confidence",
            "confirmed",
            "needs_review",
            "updated_at",
        ]
        read_only_fields = fields


class ConnectionDetailSerializer(ConnectionSerializer):
    stack_report = serializers.SerializerMethodField()
    schema_snapshot = serializers.SerializerMethodField()
    mappings = serializers.SerializerMethodField()
    repo_snapshot = serializers.SerializerMethodField()

    class Meta(ConnectionSerializer.Meta):
        fields = ConnectionSerializer.Meta.fields + [
            "stack_report",
            "schema_snapshot",
            "mappings",
            "repo_snapshot",
            "events",
        ]

    def get_stack_report(self, obj):
        snapshot = (
            RepoSnapshot.objects.filter(connection=obj).order_by("-created_at", "-id").first()
        )
        return snapshot.stack_report if snapshot else {}

    def get_schema_snapshot(self, obj):
        from .models import SchemaSnapshot

        snapshot = SchemaSnapshot.latest_for(obj)
        if snapshot is None:
            return None
        return {"source": snapshot.source, "canonical": snapshot.canonical}

    def get_mappings(self, obj):
        rows = SchemaMapping.objects.for_business(obj.business).filter(connection=obj)
        return MappingSerializer(rows.order_by("concept"), many=True).data

    def get_repo_snapshot(self, obj):
        snapshot = (
            RepoSnapshot.objects.filter(connection=obj).order_by("-created_at", "-id").first()
        )
        if snapshot is None:
            return None
        return {
            "commit_sha": snapshot.commit_sha,
            "file_count": snapshot.file_count,
            "size_bytes": snapshot.size_bytes,
            "created_at": snapshot.created_at,
        }

    def get_events(self, obj):
        events = IngestionEvent.objects.for_business(obj.business).filter(connection=obj)
        return [
            {
                "step": event.step,
                "level": event.level,
                "message": event.message,
                "created_at": event.created_at,
            }
            for event in events.order_by("-created_at", "-id")[:30]
        ]


class ConnectionCreateSerializer(serializers.Serializer):
    repo_url = serializers.CharField(max_length=500)
    branch = serializers.CharField(max_length=100, required=False, allow_blank=True, default="main")
    repo_token = serializers.CharField(
        required=False, allow_blank=True, default="", write_only=True
    )
    db_engine = serializers.ChoiceField(
        choices=["", "postgresql", "mysql", "mariadb", "sqlite"],
        required=False,
        allow_blank=True,
        default="",
    )
    db_host = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    db_port = serializers.IntegerField(
        required=False, allow_null=True, min_value=1, max_value=65535
    )
    db_name = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    db_user = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    db_password = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default="", write_only=True
    )
    db_ssl_mode = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    db_schema = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")

    def validate_repo_url(self, value):
        try:
            validate_repo_url(value)
        except InvalidRepoURL as exc:
            raise serializers.ValidationError(str(exc)) from exc
        return value.strip()

    def validate(self, attrs):
        engine = attrs.get("db_engine") or ""
        if engine:
            errors = {}
            if not attrs.get("db_name"):
                errors["db_name"] = [
                    "Database name is required when a database engine is selected."
                ]
            if engine != "sqlite":
                if not attrs.get("db_host"):
                    errors["db_host"] = ["Database host is required."]
                if not attrs.get("db_user"):
                    errors["db_user"] = ["Database user is required."]
            if errors:
                raise serializers.ValidationError(errors)
        return attrs


class MappingEntrySerializer(serializers.Serializer):
    concept = serializers.CharField(max_length=64)
    table_name = serializers.CharField(max_length=128)
    column_name = serializers.CharField(
        max_length=128, required=False, allow_blank=True, default=""
    )
    config = serializers.DictField(required=False, default=dict)
    confidence = serializers.FloatField(required=False, default=0.0, min_value=0.0, max_value=1.0)
