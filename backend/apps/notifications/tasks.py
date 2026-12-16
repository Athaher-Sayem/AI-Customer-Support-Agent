from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_order_email_task(order_id: int, event: str, old_status: str | None = None):
    from apps.orders.models import Order

    order = (
        Order.objects.select_related("user").prefetch_related("items").filter(pk=order_id).first()
    )
    if order is None:
        return
    if event == "order_placed":
        template = "notifications/order_placed.txt"
        subject = f"Order {order.order_number} placed"
    else:
        template = "notifications/order_status_changed.txt"
        subject = f"Order {order.order_number} is now {order.get_status_display()}"
    body = render_to_string(template, {"order": order, "old_status": old_status})
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [order.shipping_email or order.user.email],
        fail_silently=False,
    )
