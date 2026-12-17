from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Ticket, TicketMessage, UnansweredQuestion


class TicketMessageInline(TabularInline):
    model = TicketMessage
    extra = 0


@admin.register(Ticket)
class TicketAdmin(ModelAdmin):
    list_display = (
        "id",
        "business",
        "conversation",
        "reason",
        "priority",
        "status",
        "assignee",
        "created_at",
    )
    list_filter = ("status", "priority", "reason")
    search_fields = ("business__name", "reason")
    inlines = [TicketMessageInline]


@admin.register(TicketMessage)
class TicketMessageAdmin(ModelAdmin):
    list_display = ("ticket", "sender", "created_at")
    search_fields = ("body", "ticket__business__name")


@admin.register(UnansweredQuestion)
class UnansweredQuestionAdmin(ModelAdmin):
    list_display = ("question", "business", "language", "count", "status", "last_seen")
    list_filter = ("status", "language")
    search_fields = ("question", "business__name")
