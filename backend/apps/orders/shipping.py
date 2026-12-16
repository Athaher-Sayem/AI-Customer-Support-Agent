from decimal import Decimal

from .models import ShippingZone


def calculate_shipping(address, subtotal) -> Decimal:
    district = getattr(address, "district", None)
    if not district:
        return Decimal("0.00")
    zone = (
        ShippingZone.objects.filter(is_active=True, areas__contains=[district])
        .order_by("id")
        .first()
    )
    if zone is None:
        return Decimal("0.00")
    if zone.free_shipping_threshold is not None and subtotal >= zone.free_shipping_threshold:
        return Decimal("0.00")
    return zone.fee
