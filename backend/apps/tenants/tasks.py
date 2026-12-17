from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from .models import Lead


@shared_task
def send_lead_email_task(lead_id: int) -> str:
    lead = Lead.objects.filter(pk=lead_id).first()
    if lead is None:
        return "missing"
    recipient = settings.LEADS_NOTIFY_EMAIL or settings.DEFAULT_FROM_EMAIL
    body = render_to_string("tenants/lead_email.txt", {"lead": lead})
    send_mail(
        subject=f"New demo booking: {lead.business_name}",
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient],
    )
    return "sent"
