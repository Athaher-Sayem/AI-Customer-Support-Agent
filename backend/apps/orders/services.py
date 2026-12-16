from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.cart.services import InsufficientStock, get_or_create_cart
from apps.catalog.models import ProductVariant, StockMovement

from .coupons import CouponError, compute_discount, validate_coupon_instance
from .models import Coupon, Order, OrderItem, OrderSequence, OrderStatusHistory
from .shipping import calculate_shipping
from .signals import order_placed, order_status_changed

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


class EmptyCart(Exception):
    pass


def generate_order_number() -> str:
    year = timezone.now().year
    sequence = OrderSequence.objects.select_for_update().filter(year=year).first()
    if sequence is None:
        try:
            with transaction.atomic():
                sequence = OrderSequence.objects.create(year=year, last_value=0)
        except IntegrityError:
            sequence = OrderSequence.objects.select_for_update().get(year=year)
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


@transaction.atomic
def create_order_from_cart(user, address, *, coupon_code=None, payment_method="cod") -> Order:
    cart = get_or_create_cart(user=user)
    items = list(cart.items.select_related("variant", "variant__product").order_by("variant_id"))
    if not items:
        raise EmptyCart("Your cart is empty")

    variant_ids = [item.variant_id for item in items]
    locked_variants = {
        variant.id: variant
        for variant in ProductVariant.objects.select_for_update()
        .select_related("product")
        .filter(id__in=variant_ids)
        .order_by("id")
    }

    subtotal = Decimal("0.00")
    for item in items:
        variant = locked_variants.get(item.variant_id)
        if variant is None:
            raise InsufficientStock(0)
        if item.quantity > variant.stock:
            raise InsufficientStock(variant.stock)
        subtotal += variant.effective_price * item.quantity

    now = timezone.now()
    coupon = None
    discount = Decimal("0.00")
    if coupon_code:
        coupon = Coupon.objects.select_for_update().filter(code__iexact=coupon_code.strip()).first()
        if coupon is None:
            raise CouponError("Invalid coupon code")
        validate_coupon_instance(coupon, subtotal, now)
        discount = compute_discount(coupon, subtotal)

    shipping_fee = calculate_shipping(address, subtotal)
    total = subtotal - discount + shipping_fee
    payment_status = "cod_pending" if payment_method == "cod" else "unpaid"

    order = Order.objects.create(
        order_number=generate_order_number(),
        user=user,
        payment_method=payment_method,
        payment_status=payment_status,
        estimated_delivery=timezone.localdate() + timedelta(days=4),
        shipping_full_name=address.recipient_name,
        shipping_phone=address.phone,
        shipping_email=user.email,
        shipping_division=address.division,
        shipping_district=address.district,
        shipping_upazila=address.upazila,
        shipping_details=address.details,
        subtotal=subtotal,
        discount_total=discount,
        shipping_fee=shipping_fee,
        total=total,
        coupon=coupon,
    )

    for item in items:
        variant = locked_variants[item.variant_id]
        unit_price = variant.effective_price
        label = " / ".join(part for part in [variant.size, variant.color] if part)
        order_item = OrderItem.objects.create(
            order=order,
            variant=variant,
            product_name=variant.product.name,
            variant_label=label,
            sku=variant.sku,
            quantity=item.quantity,
            unit_price=unit_price,
            line_total=unit_price * item.quantity,
        )
        variant.stock -= item.quantity
        variant.save(update_fields=["stock"])
        StockMovement.objects.create(
            variant=variant,
            delta=-item.quantity,
            reason="sale",
            order_item=order_item,
            note=f"Order {order.order_number}",
        )

    if coupon is not None:
        coupon.used_count += 1
        coupon.save(update_fields=["used_count"])

    OrderStatusHistory.objects.create(order=order, status="pending", note="Order placed")
    cart.items.all().delete()
    transaction.on_commit(lambda: order_placed.send(sender=Order, order=order))
    return order
