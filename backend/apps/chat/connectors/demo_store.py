from django.db.models import Q

from apps.catalog.models import Product, ProductVariant
from apps.common.utils import normalize_bd_phone
from apps.orders.models import Order

from .base import BaseConnector, CustomerRef, OrderInfo, OrderItemInfo, ProductInfo


def _phone_candidates(phone: str | None) -> list[str]:
    if not phone:
        return []
    normalized = normalize_bd_phone(phone)
    candidates = {phone.strip(), normalized}
    if normalized:
        candidates.add(f"+88{normalized}")
        candidates.add(f"88{normalized}")
    return sorted(candidates)


class DemoStoreConnector(BaseConnector):
    def __init__(self, business):
        if not getattr(business, "is_demo_store", False):
            raise PermissionError(
                "DemoStoreConnector is only available for the demo store business"
            )
        self.business = business

    @staticmethod
    def _order_info(order: Order) -> OrderInfo:
        items = [
            OrderItemInfo(
                product_name=item.product_name,
                variant_label=item.variant_label,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.line_total,
            )
            for item in order.items.all()
        ]
        return OrderInfo(
            order_ref=order.order_number,
            status=order.status,
            payment_status=order.payment_status,
            total=order.total,
            currency="BDT",
            items=items,
            courier_name=order.courier_name or None,
            tracking_number=order.tracking_number or None,
            estimated_delivery=order.estimated_delivery,
            placed_at=order.created_at,
            customer_phone=order.shipping_phone or "",
            customer_email=order.shipping_email or "",
            shipping_city=order.shipping_district or None,
        )

    def get_order(self, order_ref: str) -> OrderInfo | None:
        order = (
            Order.objects.filter(order_number=(order_ref or "").strip().upper())
            .prefetch_related("items")
            .first()
        )
        return self._order_info(order) if order else None

    def list_recent_orders(self, customer: CustomerRef) -> list[OrderInfo]:
        phones = _phone_candidates(customer.phone)
        email = (customer.email or "").strip()
        if not phones and not email:
            return []
        condition = Q()
        if phones:
            condition |= Q(shipping_phone__in=phones)
        if email:
            condition |= Q(shipping_email__iexact=email)
        orders = (
            Order.objects.filter(condition)
            .prefetch_related("items")
            .order_by("-created_at", "-id")[:5]
        )
        return [self._order_info(order) for order in orders]

    @staticmethod
    def _product_info(
        product: Product, variant: ProductVariant | None = None, ref=None
    ) -> ProductInfo:
        variants = [variant] if variant is not None else list(product.variants.all())
        prices = [v.effective_price for v in variants if v.effective_price is not None]
        price = min(prices) if prices else None
        stock = sum(v.stock for v in variants) if variants else 0
        return ProductInfo(
            ref=ref or str(product.id),
            name=product.name,
            name_bn=product.name_bn,
            price=price,
            stock=stock,
            in_stock=stock > 0,
        )

    def search_products(self, query: str) -> list[ProductInfo]:
        cleaned = (query or "").strip()
        if not cleaned:
            return []
        products = (
            Product.objects.filter(is_active=True)
            .filter(Q(name__icontains=cleaned) | Q(name_bn__icontains=cleaned))
            .prefetch_related("variants")
            .order_by("id")[:5]
        )
        return [self._product_info(product) for product in products]

    def get_product(self, ref: str) -> ProductInfo | None:
        cleaned = (ref or "").strip()
        if not cleaned:
            return None
        variant = (
            ProductVariant.objects.select_related("product")
            .prefetch_related("product__variants")
            .filter(sku__iexact=cleaned)
            .first()
        )
        if variant is not None:
            return self._product_info(variant.product, variant=variant, ref=variant.sku)
        product = None
        if cleaned.isdigit():
            product = (
                Product.objects.filter(pk=int(cleaned), is_active=True)
                .prefetch_related("variants")
                .first()
            )
        if product is None:
            product = (
                Product.objects.filter(slug=cleaned, is_active=True)
                .prefetch_related("variants")
                .first()
            )
        return self._product_info(product) if product else None

    def check_stock(self, ref: str) -> ProductInfo | None:
        return self.get_product(ref)
