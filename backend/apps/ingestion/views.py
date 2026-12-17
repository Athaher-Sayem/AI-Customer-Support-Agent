from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.common.permissions import IsBusinessMember, IsBusinessOwner

from .concepts import (
    ALL_CONCEPTS,
    REQUIRED_CONCEPTS,
    CanonicalSchema,
    ProposedMapping,
    validate_mapping_entries,
)
from .models import DataSourceConnection, SchemaMapping
from .pipeline import start_connection_pipeline
from .serializers import (
    ConnectionCreateSerializer,
    ConnectionDetailSerializer,
    ConnectionSerializer,
    MappingEntrySerializer,
)


class ConnectionViewSet(
    viewsets.GenericViewSet,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
):
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsBusinessMember()]
        return [IsBusinessOwner()]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ConnectionDetailSerializer
        if self.action == "create":
            return ConnectionCreateSerializer
        return ConnectionSerializer

    def get_queryset(self):
        return DataSourceConnection.objects.for_business(self.request.business).order_by(
            "-created_at", "-id"
        )

    def create(self, request, *args, **kwargs):
        serializer = ConnectionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        connection = DataSourceConnection.objects.create(
            business=request.business,
            created_by=request.user,
            repo_url=data["repo_url"],
            branch=(data.get("branch") or "main").strip() or "main",
            repo_token=data.get("repo_token") or "",
            db_engine=data.get("db_engine") or "",
            db_host=data.get("db_host") or "",
            db_port=data.get("db_port"),
            db_name=data.get("db_name") or "",
            db_user=data.get("db_user") or "",
            db_password=data.get("db_password") or "",
            db_ssl_mode=data.get("db_ssl_mode") or "",
            db_schema=data.get("db_schema") or "",
        )
        start_connection_pipeline(connection.id)
        connection.refresh_from_db()
        return Response(ConnectionSerializer(connection).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def mapping(self, request, pk=None):
        connection = self.get_object()
        if connection.status == "confirmed":
            return Response(
                {"detail": "Mapping is confirmed. Resync the connection before editing."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        raw_entries = request.data.get("mappings")
        if not isinstance(raw_entries, list) or not raw_entries:
            return Response(
                {"mappings": ["Provide a non-empty list of mappings."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        entry_serializer = MappingEntrySerializer(data=raw_entries, many=True)
        if not entry_serializer.is_valid():
            return Response({"errors": entry_serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        schema = self._latest_schema(connection)
        if schema is None:
            return Response(
                {"detail": "No schema snapshot exists yet. Wait for the pipeline to finish."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        entries = [
            ProposedMapping(
                concept=entry["concept"],
                table_name=entry["table_name"],
                column_name=entry.get("column_name") or "",
                config=entry.get("config") or {},
                confidence=float(entry.get("confidence") or 0.0),
            )
            for entry in entry_serializer.validated_data
        ]
        errors = validate_mapping_entries(entries, schema)
        if errors:
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        for entry in entries:
            SchemaMapping.objects.update_or_create(
                connection=connection,
                concept=entry.concept,
                defaults={
                    "business": connection.business,
                    "table_name": entry.table_name,
                    "column_name": entry.column_name,
                    "config": entry.config,
                    "confidence": entry.confidence,
                    "needs_review": False,
                },
            )
        connection.save(update_fields=["updated_at"])
        return Response(self._detail_payload(connection))

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        connection = self.get_object()
        schema = self._latest_schema(connection)
        if schema is None:
            return Response(
                {"detail": "No schema snapshot exists yet. Wait for the pipeline to finish."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        rows = list(
            SchemaMapping.objects.for_business(connection.business).filter(connection=connection)
        )
        existing = {row.concept for row in rows}
        errors = [
            f"{concept}: required concept is missing"
            for concept in REQUIRED_CONCEPTS
            if concept not in existing
        ]
        entries = [
            ProposedMapping(
                concept=row.concept,
                table_name=row.table_name,
                column_name=row.column_name,
                config=row.config or {},
                confidence=row.confidence,
            )
            for row in rows
        ]
        if existing <= set(ALL_CONCEPTS):
            errors.extend(validate_mapping_entries(entries, schema))
        if errors:
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        SchemaMapping.objects.filter(pk__in=[row.pk for row in rows]).update(confirmed=True)
        connection.status = "confirmed"
        connection.save(update_fields=["status", "updated_at"])
        return Response(self._detail_payload(connection))

    @action(detail=True, methods=["post"])
    def resync(self, request, pk=None):
        connection = self.get_object()
        start_connection_pipeline(connection.id)
        connection.refresh_from_db()
        return Response(ConnectionSerializer(connection).data)

    @staticmethod
    def _latest_schema(connection) -> CanonicalSchema | None:
        from .models import SchemaSnapshot

        snapshot = (
            SchemaSnapshot.objects.filter(connection=connection, source="merged")
            .order_by("-created_at", "-id")
            .first()
        ) or SchemaSnapshot.latest_for(connection)
        if snapshot is None:
            return None
        return CanonicalSchema.model_validate(snapshot.canonical or {})

    @staticmethod
    def _detail_payload(connection):
        connection.refresh_from_db()
        return ConnectionDetailSerializer(connection).data
