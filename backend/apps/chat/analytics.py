from datetime import datetime, time, timedelta

from django.db.models import Avg
from django.utils import timezone

from apps.tickets.models import Ticket, UnansweredQuestion

from .models import Conversation, Message


def analytics_overview(business, days: int) -> dict:
    days = int(days)
    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)
    start_dt = timezone.make_aware(datetime.combine(start_date, time.min))
    conversations = Conversation.objects.for_business(business).filter(
        is_test=False, created_at__gte=start_dt
    )
    total = conversations.count()
    with_customer = conversations.filter(messages__role="customer").distinct()
    with_customer_count = with_customer.count()
    resolved_count = with_customer.filter(tickets__isnull=True).distinct().count()
    escalated = conversations.filter(tickets__isnull=False).distinct().count()
    open_tickets = (
        Ticket.objects.for_business(business)
        .filter(conversation__is_test=False)
        .exclude(status__in=["resolved", "closed"])
        .count()
    )
    open_gaps = UnansweredQuestion.objects.for_business(business).filter(status="open").count()
    avg_conf = Message.objects.filter(
        conversation__business=business,
        conversation__is_test=False,
        role="bot",
        confidence__isnull=False,
        conversation__created_at__gte=start_dt,
    ).aggregate(value=Avg("confidence"))["value"]
    counts_by_day: dict = {}
    for created_at in conversations.values_list("created_at", flat=True):
        local_date = timezone.localtime(created_at).date()
        counts_by_day[local_date] = counts_by_day.get(local_date, 0) + 1
    series = []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        series.append({"date": day.isoformat(), "count": counts_by_day.get(day, 0)})
    top_gaps = list(
        UnansweredQuestion.objects.for_business(business)
        .filter(status="open")
        .order_by("-count", "-last_seen", "id")
        .values("id", "question", "count")[:5]
    )
    return {
        "range_days": days,
        "kpis": {
            "total_conversations": total,
            "bot_resolved_rate": (
                round(resolved_count / with_customer_count, 4) if with_customer_count else 0.0
            ),
            "escalated_conversations": escalated,
            "open_tickets": open_tickets,
            "open_gaps": open_gaps,
            "avg_confidence": round(float(avg_conf), 4) if avg_conf is not None else None,
        },
        "conversations_per_day": series,
        "top_gaps": top_gaps,
    }
