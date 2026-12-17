from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(ModelAdmin):
    list_display = ("public_id", "business", "status", "language", "is_test", "created_at")
    list_filter = ("status", "language", "is_test")
    search_fields = ("public_id", "business__name")


@admin.register(Message)
class MessageAdmin(ModelAdmin):
    list_display = ("conversation", "role", "language", "confidence", "needs_human", "created_at")
    list_filter = ("role", "needs_human", "feedback")
    search_fields = ("content", "conversation__public_id")
