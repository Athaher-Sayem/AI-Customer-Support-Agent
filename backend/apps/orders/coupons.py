from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from .models import Coupon


class CouponError(Exception):
    pass


def validate_coupon(code, subtotal, user=None) -> Coupon:
    coupon = Coupon.objects.filter(code__iexact=(code or "").strip()).first()
    if coupon is None:
        raise CouponError("Invalid coupon code")
    validate_coupon_instance(coupon, subtotal, timezone.now())
    return coupon


def validate_coupon_instance(coupon: Coupon, subtotal, now=None):
    now = now or timezone.now()
    if not coupon.is_active:
        raise CouponError("Coupon is not active")
    if now < coupon.valid_from or now > coupon.valid_until:
        raise CouponError("Coupon is not valid at this time")
    if subtotal < coupon.min_order_amount:
        raise CouponError(f"Minimum order amount for this coupon is ৳{coupon.min_order_amount}")
    if coupon.max_uses is not None and coupon.used_count >= coupon.max_uses:
        raise CouponError("Coupon usage limit reached")


def compute_discount(coupon: Coupon, subtotal) -> Decimal:
    if coupon.discount_type == "percent":
        discount = (subtotal * coupon.value / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        discount = coupon.value
    return max(Decimal("0.00"), min(discount, subtotal))
