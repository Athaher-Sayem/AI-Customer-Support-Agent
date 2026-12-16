from django.db import transaction
from django.dispatch import receiver

from apps.orders.signals import order_placed, order_status_changed

from .tasks import send_order_email_task


@receiver(order_placed, dispatch_uid="notifications.handle_order_placed")
def handle_order_placed(sender, order, **kwargs):
    transaction.on_commit(lambda: send_order_email_task.delay(order.id, "order_placed"))


@receiver(order_status_changed, dispatch_uid="notifications.handle_order_status_changed")
def handle_order_status_changed(sender, order, old_status=None, **kwargs):
    transaction.on_commit(
        lambda: send_order_email_task.delay(order.id, "order_status_changed", old_status=old_status)
    )
