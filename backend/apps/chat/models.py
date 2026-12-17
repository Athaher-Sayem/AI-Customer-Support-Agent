import uuid
from datetime import timedelta

from django.db import models
from django.utils import timezone

from apps.common.scoping import BusinessScopedModel


def default_session_expiry():
    return timezone.now() + timedelta(hours=24)


class Conversation(BusinessScopedModel):
    STATUS_CHOICES = [
        ("bot", "Bot"),
        ("waiting_human", "Waiting for human"),
        ("with_human", "With human"),
        ("closed", "Closed"),
    ]

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    session_token_hash = models.CharField(max_length=64, blank=True, default="")
    session_expires_at = models.DateTimeField(default=default_session_expiry)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="bot")
    language = models.CharField(max_length=10, default="en")
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    verified_order_refs = models.JSONField(default=list, blank=True)
    verified_customer_phone = models.CharField(max_length=20, blank=True, default="")
    verified_customer_email = models.EmailField(blank=True, default="")
    is_test = models.BooleanField(default=False)
    visitor_meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Conversation {self.public_id} ({self.status})"


class Message(models.Model):
    ROLE_CHOICES = [
        ("customer", "Customer"),
        ("bot", "Bot"),
        ("agent", "Agent"),
        ("system", "System"),
    ]
    FEEDBACK_CHOICES = [("up", "Thumbs up"), ("down", "Thumbs down")]

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    language = models.CharField(max_length=10, blank=True, default="")
    sources = models.JSONField(default=list, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    answerable = models.BooleanField(null=True, blank=True)
    needs_human = models.BooleanField(default=False)
    ui = models.JSONField(default=list, blank=True)
    feedback = models.CharField(max_length=8, choices=FEEDBACK_CHOICES, blank=True, default="")
    sender_name = models.CharField(max_length=150, blank=True, default="")
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"


class ToolCallLog(models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="tool_logs"
    )
    tool_name = models.CharField(max_length=50)
    arguments = models.JSONField(default=dict, blank=True)
    result_summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.tool_name} @ {self.created_at}"
