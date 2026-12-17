from datetime import timedelta

import pytest
from django.utils import timezone

from apps.chat.analytics import analytics_overview
from apps.chat.models import Conversation, Message
from apps.knowledge.models import Chunk, Document, KnowledgeSource
from apps.tickets.models import Ticket, UnansweredQuestion

pytestmark = pytest.mark.django_db


def make_conversation(business, *, is_test=False, with_customer=True, confidence=None, bot=True):
    conversation = Conversation.objects.create(business=business, is_test=is_test)
    if with_customer:
        Message.objects.create(conversation=conversation, role="customer", content="Hello")
    if bot:
        Message.objects.create(
            conversation=conversation, role="bot", content="Hi", confidence=confidence
        )
    return conversation


def test_kpis_and_bot_resolved_rate_ignore_test_conversations(business):
    conv1 = make_conversation(business, confidence=0.8)
    conv2 = make_conversation(business, confidence=0.6)
    Ticket.objects.create(business=business, conversation=conv2, reason="unanswerable")
    conv3 = make_conversation(business, with_customer=False, confidence=None)
    conv4 = make_conversation(business, is_test=True, confidence=0.1)
    Ticket.objects.create(business=business, conversation=conv4, reason="unanswerable")
    conv5 = make_conversation(business, confidence=None, bot=False)
    Ticket.objects.create(business=business, conversation=conv5, reason="unanswerable")
    Message.objects.create(conversation=conv1, role="bot", content="Again", confidence=0.8)

    data = analytics_overview(business, 7)
    kpis = data["kpis"]
    assert kpis["total_conversations"] == 4
    assert kpis["bot_resolved_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert kpis["escalated_conversations"] == 2
    assert kpis["open_tickets"] == 2
    assert kpis["avg_confidence"] == pytest.approx(0.7333, abs=1e-3)
    assert data["range_days"] == 7
    _ = conv3


def test_conversations_per_day_zero_filled_for_range(business):
    today = timezone.localdate()
    c1 = make_conversation(business)
    c2 = make_conversation(business)
    old = make_conversation(business)
    Conversation.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=2))
    data = analytics_overview(business, 7)
    series = data["conversations_per_day"]
    assert len(series) == 7
    assert series[-1] == {"date": today.isoformat(), "count": 2}
    assert series[-3] == {"date": (today - timedelta(days=2)).isoformat(), "count": 1}
    assert sum(point["count"] for point in series) == 3
    assert all(point["count"] == 0 for point in series[:-3] + series[-2:-1])
    _ = c1, c2


def test_top_gaps_ordered_and_limited(business):
    counts = [5, 1, 7, 2, 9, 3, 4]
    for index, count in enumerate(counts):
        UnansweredQuestion.objects.create(
            business=business, question=f"Question {index}", count=count
        )
    UnansweredQuestion.objects.create(
        business=business, question="Answered huge", count=99, status="answered"
    )
    data = analytics_overview(business, 30)
    gaps = data["top_gaps"]
    assert len(gaps) == 5
    assert [gap["count"] for gap in gaps] == [9, 7, 5, 4, 3]
    assert gaps[0]["question"] == "Question 4"
    assert all(set(gap) == {"id", "question", "count"} for gap in gaps)
    assert len(data["conversations_per_day"]) == 30
    assert analytics_overview(business, 90)["range_days"] == 90


def test_avg_confidence_ignores_null_and_empty_business(business, other_business):
    Message.objects.create(
        conversation=Conversation.objects.create(business=business),
        role="bot",
        content="No confidence",
        confidence=None,
    )
    Message.objects.create(
        conversation=Conversation.objects.create(business=business),
        role="bot",
        content="Confident",
        confidence=0.8,
    )
    assert analytics_overview(business, 7)["kpis"]["avg_confidence"] == pytest.approx(0.8)
    assert analytics_overview(other_business, 7)["kpis"]["avg_confidence"] is None
    assert analytics_overview(other_business, 7)["kpis"]["bot_resolved_rate"] == 0.0


def test_analytics_ignores_other_business_data(business, other_business):
    make_conversation(business)
    make_conversation(other_business, confidence=0.2)
    UnansweredQuestion.objects.create(business=other_business, question="Other gap", count=50)
    data = analytics_overview(business, 7)
    assert data["kpis"]["total_conversations"] == 1
    assert data["kpis"]["avg_confidence"] is None
    assert data["top_gaps"] == []
    _ = (Chunk, Document, KnowledgeSource)
