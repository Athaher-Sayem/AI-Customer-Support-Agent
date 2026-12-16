from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ProductVariant, StockMovement

from .models import Order, OrderSequence, OrderStatusHistory
from .signals import order_status_changed

ALLOWED_TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"out_for_delivery", "returned"},
    "out_for_delivery": {"delivered", "returned"},
    "delivered": {"returned"},
    "returned": {"refunded"},
    "cancelled": set(),
    "refunded": set(),
}

RESTOCK_STATUSES = {"cancelled", "returned"}


class InvalidTransition(Exception):
    pass


def generate_order_number() -> str:
    year = timezone.now().year
    sequence, _ = OrderSequence.objects.select_for_update().get_or_create(
        year=year, defaults={"last_value": 0}
    )
    sequence.last_value += 1
    sequence.save(update_fields=["last_value"])
    return f"ORD-{year}-{sequence.last_value:06d}"


@transaction.atomic
def transition_order_status(order, new_status, *, changed_by=None, note=""):
    order = Order.objects.select_for_update().get(pk=order.pk)
    old_status = order.status
    if new_status == old_status or new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
        raise InvalidTransition(f"Cannot change order status from {old_status} to {new_status}")

    order.status = new_status
    update_fields = ["status", "updated_at"]

    if new_status in RESTOCK_STATUSES:
        for item in order.items.all():
            variant = ProductVariant.objects.select_for_update().get(pk=item.variant_id)
            variant.stock += item.quantity
            variant.save(update_fields=["stock"])
            StockMovement.objects.create(
                variant=variant,
                delta=item.quantity,
                reason="return",
                order_item=item,
                note=f"Order {order.order_number} {new_status}",
                created_by=changed_by,
            )

    if new_status == "delivered" and order.payment_method == "cod":
        order.payment_status = "paid"
        update_fields.append("payment_status")

    order.save(update_fields=update_fields)
    OrderStatusHistory.objects.create(
        order=order, status=new_status, note=note, changed_by=changed_by
    )
    order_status_changed.send(sender=Order, order=order, old_status=old_status)
    return order
