import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from pgvector.django import HnswIndex, VectorField

from apps.common.scoping import BusinessScopedModel


class Ticket(BusinessScopedModel):
    REASON_CHOICES = [
        ("unanswerable", "Unanswerable"),
        ("low_confidence", "Low confidence"),
        ("human_requested", "Human requested"),
        ("negative_sentiment", "Negative sentiment"),
        ("repeated_failure", "Repeated failure"),
        ("verification_lockout", "Verification lockout"),
        ("sensitive_topic", "Sensitive topic"),
        ("invalid_model_output", "Invalid model output"),
        ("other", "Other"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]
    STATUS_CHOICES = [
        ("open", "Open"),
        ("assigned", "Assigned"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]

    conversation = models.ForeignKey(
        "chat.Conversation", on_delete=models.CASCADE, related_name="tickets"
    )
    reason = models.CharField(max_length=24, choices=REASON_CHOICES, default="other")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="open")
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_tickets",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        indexes = [models.Index(fields=["business", "status"])]

    def __str__(self):
        return f"Ticket {self.pk} ({self.reason}, {self.status})"


class TicketMessage(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.ticket_id}: {self.body[:40]}"


class UnansweredQuestion(BusinessScopedModel):
    LANGUAGE_CHOICES = [("bn", "Bangla"), ("en", "English"), ("banglish", "Banglish")]
    STATUS_CHOICES = [("open", "Open"), ("answered", "Answered"), ("ignored", "Ignored")]

    question = models.TextField()
    language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default="en")
    embedding = VectorField(dimensions=settings.EMBEDDING_DIM, null=True, blank=True)
    cluster_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    count = models.PositiveIntegerField(default=1)
    variants = models.JSONField(default=list, blank=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="open")
    source_message = models.ForeignKey(
        "chat.Message", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    resolved_faq = models.ForeignKey(
        "knowledge.FAQEntry", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-count", "-last_seen", "-id"]
        indexes = [
            models.Index(fields=["business", "status", "cluster_id"]),
            HnswIndex(
                name="unanswered_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ]

    def __str__(self):
        return f"{self.question[:50]} (x{self.count})"


class CSATRating(BusinessScopedModel):
    conversation = models.ForeignKey(
        "chat.Conversation", on_delete=models.CASCADE, related_name="csat_ratings"
    )
    ticket = models.ForeignKey(
        "tickets.Ticket",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="csat_ratings",
    )
    score = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "ticket"],
                condition=models.Q(ticket__isnull=False),
                name="uniq_csat_conversation_ticket",
            )
        ]

    def __str__(self):
        return f"CSAT {self.score}/5 for conversation {self.conversation_id}"
