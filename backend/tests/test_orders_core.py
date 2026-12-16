from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import transaction
from freezegun import freeze_time

from apps.catalog.models import Brand, Category, Product, ProductVariant, StockMovement
from apps.orders.models import Order, OrderItem, OrderStatusHistory
from apps.orders.services import InvalidTransition, generate_order_number, transition_order_status
from apps.orders.signals import order_status_changed

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def variant():
    category = Category.objects.create(name="Men", slug="men")
    brand = Brand.objects.create(name="Aarong", slug="aarong")
    product = Product.objects.create(
        category=category, brand=brand, name="Panjabi", name_bn="জামা", slug="panjabi"
    )
    return ProductVariant.objects.create(
        product=product, size="M", color="White", sku="PAN-M", price=Decimal("1000"), stock=10
    )


def make_order(
    variant, quantity=2, *, status="pending", payment_method="cod", payment_status="unpaid"
):
    user = User.objects.create_user(
        email=f"u{Order.objects.count()}@example.com", password="V7t!qR2mZx9#", full_name="U"
    )
    total = variant.price * quantity
    order = Order.objects.create(
        order_number=generate_order_number(),
        user=user,
        status=status,
        payment_method=payment_method,
        payment_status=payment_status,
        subtotal=total,
        total=total,
        shipping_full_name="U",
        shipping_phone="01712345678",
        shipping_email=user.email,
        shipping_division="Dhaka",
        shipping_district="Dhaka",
        shipping_upazila="Dhanmondi",
        shipping_details="House 1",
        estimated_delivery=date(2026, 12, 20),
    )
    OrderItem.objects.create(
        order=order,
        variant=variant,
        product_name=variant.product.name,
        variant_label=f"{variant.size} / {variant.color}",
        sku=variant.sku,
        quantity=quantity,
        unit_price=variant.price,
        line_total=total,
    )
    OrderStatusHistory.objects.create(order=order, status="pending", note="Order placed")
    return order


def test_generate_order_number_format_and_sequence():
    with freeze_time("2026-12-16"):
        with transaction.atomic():
            assert generate_order_number() == "ORD-2026-000001"
            assert generate_order_number() == "ORD-2026-000002"
    with freeze_time("2027-01-02"):
        with transaction.atomic():
            assert generate_order_number() == "ORD-2027-000001"


def test_valid_transition_appends_history(variant):
    with freeze_time("2026-12-16"):
        order = make_order(variant)
    updated = transition_order_status(order, "confirmed", note="Payment seen")
    assert updated.status == "confirmed"
    history = list(OrderStatusHistory.objects.filter(order=order).values_list("status", "note"))
    assert history == [("pending", "Order placed"), ("confirmed", "Payment seen")]


def test_invalid_transition_raises_and_rolls_back(variant):
    with freeze_time("2026-12-16"):
        order = make_order(variant, status="delivered")
    before = OrderStatusHistory.objects.filter(order=order).count()
    with pytest.raises(InvalidTransition):
        transition_order_status(order, "processing")
    order.refresh_from_db()
    assert order.status == "delivered"
    assert OrderStatusHistory.objects.filter(order=order).count() == before


def test_cancel_restores_stock_with_return_movement_once(variant):
    with freeze_time("2026-12-16"):
        order = make_order(variant, quantity=2)
    variant.stock = 8
    variant.save(update_fields=["stock"])
    StockMovement.objects.create(
        variant=variant, delta=-2, reason="sale", order_item=order.items.first()
    )
    transition_order_status(order, "confirmed")
    transition_order_status(order, "cancelled", note="Customer cancelled")
    variant.refresh_from_db()
    assert variant.stock == 10
    movements = StockMovement.objects.filter(variant=variant, reason="return")
    assert movements.count() == 1
    assert movements.first().delta == 2
    assert movements.first().order_item_id == order.items.first().id
    with pytest.raises(InvalidTransition):
        transition_order_status(order, "cancelled")
    assert StockMovement.objects.filter(variant=variant, reason="return").count() == 1


def test_delivered_cod_becomes_paid(variant):
    with freeze_time("2026-12-16"):
        order = make_order(variant, payment_method="cod", payment_status="cod_pending")
    for status in ["confirmed", "processing", "shipped", "out_for_delivery", "delivered"]:
        order = transition_order_status(order, status)
    order.refresh_from_db()
    assert order.status == "delivered"
    assert order.payment_status == "paid"


def test_status_change_signal_emitted(variant):
    received = []

    def receiver(sender, order, old_status, **kwargs):
        received.append((order.order_number, old_status, order.status))

    order_status_changed.connect(receiver, weak=False)
    try:
        with freeze_time("2026-12-16"):
            order = make_order(variant)
        transition_order_status(order, "confirmed")
    finally:
        order_status_changed.disconnect(receiver)
    assert received == [(order.order_number, "pending", "confirmed")]
