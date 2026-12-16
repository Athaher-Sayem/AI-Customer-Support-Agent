import re

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product, ProductVariant
from apps.orders.models import Coupon, Order, ShippingZone

pytestmark = pytest.mark.django_db

User = get_user_model()
BANGLA = re.compile(r"[\u0980-\u09FF]")


def test_seed_creates_expected_counts_and_bilingual_products():
    call_command("seed_demo_store")
    assert Category.objects.count() == 8
    assert Product.objects.count() == 40
    assert Product.objects.filter(is_active=True).count() == 40
    assert ProductVariant.objects.count() == 120
    for product in Product.objects.all():
        assert product.name_bn and BANGLA.search(product.name_bn), product.name
        assert BANGLA.search(product.description_bn), product.name
        variants = list(product.variants.all())
        assert len(variants) == 3
        assert all(v.sku and v.stock >= 0 for v in variants)
    customer_emails = list(
        User.objects.filter(email__startswith="customer").values_list("email", flat=True)
    )
    assert len(customer_emails) == 20
    assert all(
        BANGLA.search(a.recipient_name) is not None or a.recipient_name
        for a in User.objects.get(email="customer01@demo.local").addresses.all()
    )
    owner = User.objects.get(email="owner@demo.local")
    assert owner.is_superuser and owner.is_staff
    assert ShippingZone.objects.count() == 2
    assert Coupon.objects.count() == 2


def test_orders_cover_mixed_statuses_with_tracking():
    call_command("seed_demo_store")
    orders = list(Order.objects.prefetch_related("items").all())
    assert len(orders) == 60
    statuses = {o.status for o in orders}
    assert statuses == {
        "pending",
        "confirmed",
        "processing",
        "shipped",
        "out_for_delivery",
        "delivered",
        "cancelled",
        "returned",
        "refunded",
    }
    for order in orders:
        assert re.fullmatch(r"ORD-\d{4}-\d{6}", order.order_number)
        assert order.items.count() >= 1
        history = list(order.status_history.values_list("status", flat=True))
        assert history[-1] == order.status
        if order.status in {"shipped", "out_for_delivery", "delivered", "returned", "refunded"}:
            assert order.courier_name and order.tracking_number and order.estimated_delivery


def test_seed_is_idempotent_and_reset_works():
    call_command("seed_demo_store")
    first_order = Order.objects.order_by("id").first()
    call_command("seed_demo_store")
    assert Product.objects.count() == 40
    assert Order.objects.count() == 60
    assert Order.objects.order_by("id").first().pk == first_order.pk
    Category.objects.create(name="Stale", slug="stale-cat")
    call_command("seed_demo_store", "--reset")
    assert Product.objects.count() == 40
    assert Order.objects.count() == 60
    assert not Category.objects.filter(slug="stale-cat").exists()


def test_swagger_docs_and_schema_return_200():
    client = APIClient()
    docs = client.get("/api/docs/")
    assert docs.status_code == 200
    schema = client.get("/api/schema/")
    assert schema.status_code == 200
    assert b"openapi" in schema.content.lower()
