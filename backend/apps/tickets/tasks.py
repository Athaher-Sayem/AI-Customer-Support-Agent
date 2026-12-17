from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from apps.tenants.models import BusinessMember

from .models import Ticket


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def notify_escalation_task(ticket_id: int):
    ticket = Ticket.objects.select_related("business", "conversation").filter(pk=ticket_id).first()
    if ticket is None:
        return
    business = ticket.business
    seen: set[str] = set()
    recipients: list[str] = []

    def add(email: str | None):
        if not email or not email.strip():
            return
        cleaned = email.strip()
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            recipients.append(cleaned)

    add(business.escalation_email)
    for member in BusinessMember.objects.filter(business=business).select_related("user"):
        add(member.user.email)
    if not recipients:
        return
    last_customer = (
        ticket.conversation.messages.filter(role="customer").order_by("-created_at", "-id").first()
    )
    last_message = (last_customer.content if last_customer else "")[:500]
    body = render_to_string(
        "tickets/escalation_email.txt",
        {
            "ticket": ticket,
            "business": business,
            "last_message": last_message,
            "dashboard_url": settings.DASHBOARD_URL,
        },
    )
    subject = f"[Ticket #{ticket.id}] {ticket.priority.title()} {ticket.reason.replace('_', ' ')}"
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        recipients,
        fail_silently=False,
    )
