from django.conf import settings
from django.db import models

from apps.common.crypto import EncryptedTextField
from apps.common.scoping import BusinessScopedModel


class DataSourceConnection(BusinessScopedModel):
    ENGINE_CHOICES = [
        ("postgresql", "PostgreSQL"),
        ("mysql", "MySQL"),
        ("mariadb", "MariaDB"),
        ("sqlite", "SQLite"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("cloning", "Cloning"),
        ("detecting", "Detecting stack"),
        ("extracting", "Extracting schema"),
        ("introspecting", "Introspecting database"),
        ("merging", "Merging schema"),
        ("proposing", "Proposing mapping"),
        ("mapping_ready", "Mapping ready"),
        ("confirmed", "Confirmed"),
        ("failed", "Failed"),
    ]

    repo_url = models.URLField(max_length=500)
    branch = models.CharField(max_length=100, default="main")
    repo_token = EncryptedTextField(blank=True, default="")
    db_engine = models.CharField(max_length=16, choices=ENGINE_CHOICES, blank=True, default="")
    db_host = models.CharField(max_length=255, blank=True, default="")
    db_port = models.PositiveIntegerField(null=True, blank=True)
    db_name = models.CharField(max_length=255, blank=True, default="")
    db_user = models.CharField(max_length=255, blank=True, default="")
    db_password = EncryptedTextField(blank=True, default="")
    db_ssl_mode = models.CharField(max_length=32, blank=True, default="")
    db_schema = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="pending")
    error_message = models.TextField(blank=True, default="")
    has_write_access = models.BooleanField(null=True, blank=True)
    write_access_warning = models.TextField(blank=True, default="")
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["business", "status"])]

    def __str__(self):
        return f"Connection {self.pk}: {self.repo_url}"


class RepoSnapshot(BusinessScopedModel):
    connection = models.ForeignKey(
        DataSourceConnection, on_delete=models.CASCADE, related_name="repo_snapshots"
    )
    commit_sha = models.CharField(max_length=64, blank=True, default="")
    file_count = models.PositiveIntegerField(default=0)
    size_bytes = models.BigIntegerField(default=0)
    stack_report = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, default="ready")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Repo snapshot {self.pk} ({self.commit_sha[:8]})"


class SchemaSnapshot(BusinessScopedModel):
    SOURCE_CHOICES = [("code", "Code"), ("live", "Live"), ("merged", "Merged")]

    connection = models.ForeignKey(
        DataSourceConnection, on_delete=models.CASCADE, related_name="schema_snapshots"
    )
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="merged")
    canonical = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Schema snapshot {self.pk} ({self.source})"

    @classmethod
    def latest_for(cls, connection):
        return cls.objects.filter(connection=connection).order_by("-created_at", "-id").first()


class SchemaMapping(BusinessScopedModel):
    connection = models.ForeignKey(
        DataSourceConnection, on_delete=models.CASCADE, related_name="mappings"
    )
    concept = models.CharField(max_length=64)
    table_name = models.CharField(max_length=128)
    column_name = models.CharField(max_length=128, blank=True, default="")
    config = models.JSONField(default=dict, blank=True)
    confidence = models.FloatField(default=0.0)
    confirmed = models.BooleanField(default=False)
    needs_review = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["concept"]
        constraints = [
            models.UniqueConstraint(
                fields=["connection", "concept"], name="uniq_mapping_concept_per_connection"
            )
        ]

    def __str__(self):
        return f"{self.concept} -> {self.table_name}.{self.column_name}"


class IngestionEvent(BusinessScopedModel):
    LEVEL_CHOICES = [("info", "Info"), ("warning", "Warning"), ("error", "Error")]

    connection = models.ForeignKey(
        DataSourceConnection, on_delete=models.CASCADE, related_name="events"
    )
    step = models.CharField(max_length=40)
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="info")
    message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.level}: {self.step}"
