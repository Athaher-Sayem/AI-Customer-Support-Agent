import uuid

import pytest
from django.contrib import admin

from apps.chat.models import Conversation
from apps.tickets.models import Ticket, TicketMessage, UnansweredQuestion

pytestmark = pytest.mark.django_db


def test_ticket_defaults_and_choices(business):
    conversation = Conversation.objects.create(business=business)
    ticket = Ticket.objects.create(business=business, conversation=conversation)
    assert ticket.status == "open"
    assert ticket.priority == "normal"
    assert ticket.reason == "other"
    assert ticket.assignee_id is None and ticket.resolved_at is None
    assert "unanswerable" in dict(Ticket.REASON_CHOICES)
    assert "urgent" in dict(Ticket.PRIORITY_CHOICES)


def test_unanswered_defaults_and_cluster_id(business):
    row = UnansweredQuestion.objects.create(business=business, question="Do you deliver to Sylhet?")
    assert row.count == 1 and row.variants == [] and row.status == "open"
    assert isinstance(row.cluster_id, uuid.UUID)
    assert row.last_seen is not None and row.embedding is None
    assert row.source_message_id is None and row.resolved_faq_id is None


def test_ticket_messages_ordered(business):
    ticket = Ticket.objects.create(
        business=business, conversation=Conversation.objects.create(business=business)
    )
    first = TicketMessage.objects.create(ticket=ticket, body="first")
    second = TicketMessage.objects.create(ticket=ticket, body="second")
    assert list(ticket.messages.values_list("pk", flat=True)) == [first.pk, second.pk]


def test_unanswered_scoped_and_admin_registered(business, other_business):
    UnansweredQuestion.objects.create(business=business, question="A")
    UnansweredQuestion.objects.create(business=other_business, question="B")
    assert list(
        UnansweredQuestion.objects.for_business(business).values_list("question", flat=True)
    ) == ["A"]
    assert Ticket in admin.site._registry
    assert TicketMessage in admin.site._registry
    assert UnansweredQuestion in admin.site._registry
