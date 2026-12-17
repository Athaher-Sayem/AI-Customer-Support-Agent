from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from pgvector.django import HnswIndex, VectorField

from apps.common.scoping import BusinessScopedModel


class KnowledgeSource(BusinessScopedModel):
    KIND_CHOICES = [("upload", "Upload"), ("faq", "FAQ"), ("repo", "Repository")]

    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default="upload")
    name = models.CharField(max_length=200)
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.name}"


class Document(BusinessScopedModel):
    FILE_TYPE_CHOICES = [
        ("pdf", "PDF"),
        ("docx", "DOCX"),
        ("txt", "Text"),
        ("md", "Markdown"),
        ("csv", "CSV FAQs"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("ready", "Ready"),
        ("failed", "Failed"),
    ]
    PROGRESS_STAGE_CHOICES = [
        ("uploaded", "Uploaded"),
        ("reading", "Reading"),
        ("understanding", "Understanding"),
        ("ready", "Ready"),
        ("failed", "Failed"),
    ]

    source = models.ForeignKey(KnowledgeSource, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="knowledge/%Y/%m/")
    file_type = models.CharField(max_length=8, choices=FILE_TYPE_CHOICES)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="pending")
    progress_stage = models.CharField(
        max_length=16, choices=PROGRESS_STAGE_CHOICES, default="uploaded"
    )
    error_message = models.TextField(blank=True)
    page_count = models.PositiveIntegerField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title


class FAQEntry(BusinessScopedModel):
    question_en = models.TextField(blank=True)
    question_bn = models.TextField(blank=True)
    answer_en = models.TextField(blank=True)
    answer_bn = models.TextField(blank=True)
    source = models.ForeignKey(
        KnowledgeSource, null=True, blank=True, on_delete=models.SET_NULL, related_name="faqs"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "FAQ entry"
        verbose_name_plural = "FAQ entries"

    def __str__(self):
        return self.question_en or self.question_bn or f"FAQ {self.pk}"

    def clean(self):
        errors = {}
        if not (self.question_en or "").strip() and not (self.question_bn or "").strip():
            errors["question_en"] = "Provide a question in English or Bangla."
        if not (self.answer_en or "").strip() and not (self.answer_bn or "").strip():
            errors["answer_en"] = "Provide an answer in English or Bangla."
        if errors:
            raise ValidationError(errors)


class Chunk(BusinessScopedModel):
    LANGUAGE_CHOICES = [("bn", "Bangla"), ("en", "English"), ("mixed", "Mixed")]

    source = models.ForeignKey(KnowledgeSource, on_delete=models.CASCADE, related_name="chunks")
    document = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.CASCADE, related_name="chunks"
    )
    faq = models.ForeignKey(
        FAQEntry, null=True, blank=True, on_delete=models.CASCADE, related_name="chunks"
    )
    text = models.TextField()
    language = models.CharField(max_length=8, choices=LANGUAGE_CHOICES, default="en")
    embedding = VectorField(dimensions=settings.EMBEDDING_DIM, null=True, blank=True)
    source_title = models.CharField(max_length=255)
    page = models.PositiveIntegerField(null=True, blank=True)
    chunk_index = models.PositiveIntegerField(default=0)
    token_count = models.PositiveIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(document__isnull=False, faq__isnull=True)
                | Q(document__isnull=True, faq__isnull=False),
                name="chunk_exactly_one_owner",
            )
        ]
        indexes = [
            HnswIndex(
                name="chunk_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
            GinIndex(SearchVector("text", config="simple"), name="chunk_text_gin"),
        ]

    def __str__(self):
        return f"Chunk {self.pk}: {self.source_title[:40]}"
