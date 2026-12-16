import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connections
from django.utils import timezone
from freezegun import freeze_time
from rest_framework.test import APIClient

from apps.accounts.models import Address
from apps.cart.models import CartItem
from apps.cart.services import get_or_create_cart
from apps.catalog.models import Brand, Category, Product, ProductVariant, StockMovement
from apps.orders.coupons import CouponError, compute_discount, validate_coupon
from apps.orders.models import Coupon, Order, ShippingZone
from apps.orders.services import create_order_from_cart
from apps.orders.shipping import calculate_shipping

pytestmark = pytest.mark.django_db

User = get_user_model()
PASSWORD = "V7t!qR2mZx9#"


@pytest.fixture
def store():
    dhaka = ShippingZone.objects.create(
        name="Inside Dhaka",
        areas=["Dhaka", "Gazipur"],
        fee=Decimal("60"),
        free_shipping_threshold=Decimal("2000"),
    )
    outside = ShippingZone.objects.create(
        name="Outside Dhaka",
        areas=["Chattogram", "Sylhet"],
        fee=Decimal("120"),
        free_shipping_threshold=Decimal("2000"),
    )
    category = Category.objects.create(name="Men", slug="men")
    brand = Brand.objects.create(name="Aarong", slug="aarong")
    product = Product.objects.create(
        category=category, brand=brand, name="Panjabi", name_bn="জামা", slug="panjabi"
    )
    variant = ProductVariant.objects.create(
        product=product, size="M", color="White", sku="PAN-M", price=Decimal("1000"), stock=10
    )
    user = User.objects.create_user(email="a@example.com", password=PASSWORD, full_name="A")
    other = User.objects.create_user(email="b@example.com", password=PASSWORD, full_name="B")
    address = Address.objects.create(
        user=user,
        label="Home",
        recipient_name="A",
        phone="01712345678",
        division="Dhaka",
        district="Dhaka",
        upazila="Dhanmondi",
        details="House 1",
        is_default=True,
    )
    outside_address = Address.objects.create(
        user=user,
        label="Outside",
        recipient_name="A",
        phone="01712345678",
        division="Chattogram",
        district="Chattogram",
        upazila="Panchlaish",
        details="House 2",
    )
    return {
        "dhaka": dhaka,
        "outside": outside,
        "product": product,
        "variant": variant,
        "user": user,
        "other": other,
        "address": address,
        "outside_address": outside_address,
    }


@pytest.fixture
def coupon():
    now = timezone.now()
    return Coupon.objects.create(
        code="SAVE10",
        discount_type="percent",
        value=Decimal("10"),
        min_order_amount=Decimal("0"),
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=10),
        max_uses=2,
    )


def add_to_cart(user, variant, quantity):
    cart = get_or_create_cart(user=user)
    return CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)


def test_shipping_dhaka_vs_outside_and_free_threshold(store):
    assert calculate_shipping(store["address"], Decimal("1000")) == Decimal("60")
    assert calculate_shipping(store["outside_address"], Decimal("1000")) == Decimal("120")
    assert calculate_shipping(store["address"], Decimal("2000")) == Decimal("0")
    assert calculate_shipping(store["outside_address"], Decimal("2500")) == Decimal("0")


def test_percent_and_fixed_coupon_math_and_errors(store, coupon):
    with freeze_time(timezone.now()):
        validated = validate_coupon("save10", Decimal("1000"))
        assert validated.pk == coupon.pk
        assert compute_discount(validated, Decimal("1000")) == Decimal("100.00")
        fixed = Coupon.objects.create(
            code="FLAT150",
            discount_type="fixed",
            value=Decimal("150"),
            valid_from=timezone.now() - timedelta(days=1),
            valid_until=timezone.now() + timedelta(days=1),
        )
        assert compute_discount(fixed, Decimal("1000")) == Decimal("150.00")
        assert compute_discount(fixed, Decimal("100")) == Decimal("100.00")
        with pytest.raises(CouponError):
            validate_coupon("NOPE", Decimal("1000"))
        coupon.min_order_amount = Decimal("5000")
        coupon.save(update_fields=["min_order_amount"])
        with pytest.raises(CouponError, match="Minimum order"):
            validate_coupon("SAVE10", Decimal("1000"))
        coupon.min_order_amount = Decimal("0")
        coupon.is_active = False
        coupon.save(update_fields=["min_order_amount", "is_active"])
        with pytest.raises(CouponError):
            validate_coupon("SAVE10", Decimal("1000"))


def test_coupon_expired_and_max_uses_errors(coupon):
    coupon.max_uses = 1
    coupon.used_count = 1
    coupon.save(update_fields=["max_uses", "used_count"])
    now = timezone.now()
    with freeze_time(now):
        with pytest.raises(CouponError, match="usage limit"):
            validate_coupon("SAVE10", Decimal("1000"))
    coupon.used_count = 0
    coupon.valid_until = now - timedelta(seconds=1)
    coupon.save(update_fields=["used_count", "valid_until"])
    with freeze_time(now):
        with pytest.raises(CouponError, match="not valid"):
            validate_coupon("SAVE10", Decimal("1000"))


def test_checkout_builds_order_items_totals_history_and_clears_cart(store, coupon):
    client = APIClient()
    client.force_authenticate(user=store["user"])
    add_to_cart(store["user"], store["variant"], 2)
    r = client.post(
        "/api/v1/orders/",
        {"address_id": store["address"].id, "coupon_code": "save10"},
        format="json",
    )
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["order_number"].startswith("ORD-")
    assert body["status"] == "pending" and body["payment_status"] == "cod_pending"
    assert Decimal(body["subtotal"]) == Decimal("2000.00")
    assert Decimal(body["discount_total"]) == Decimal("200.00")
    assert Decimal(body["shipping_fee"]) == Decimal("0.00")
    assert Decimal(body["total"]) == Decimal("1800.00")
    assert len(body["items"]) == 1 and body["items"][0]["line_total"] == "2000.00"
    order = Order.objects.get(order_number=body["order_number"])
    store["variant"].refresh_from_db()
    assert store["variant"].stock == 8
    assert (
        StockMovement.objects.filter(
            variant=store["variant"], reason="sale", delta=-2, order_item__order=order
        ).count()
        == 1
    )
    coupon.refresh_from_db()
    assert coupon.used_count == 1
    assert list(order.status_history.values_list("status", "note")) == [("pending", "Order placed")]
    assert list(order.items.values_list("sku", "quantity", "unit_price", "line_total")) == [
        ("PAN-M", 2, Decimal("1000.00"), Decimal("2000.00"))
    ]
    assert client.get("/api/v1/cart/").json()["items"] == []
    detail = client.get(f"/api/v1/orders/{order.order_number}/")
    assert detail.status_code == 200 and detail.json()["order_number"] == order.order_number
    other = APIClient()
    other.force_authenticate(user=store["other"])
    assert other.get(f"/api/v1/orders/{order.order_number}/").status_code == 404
    assert other.post(f"/api/v1/orders/{order.order_number}/cancel/").status_code == 404


def test_checkout_insufficient_stock_400_leaves_no_order(store, coupon):
    client = APIClient()
    client.force_authenticate(user=store["user"])
    add_to_cart(store["user"], store["variant"], 1)
    store["variant"].stock = 0
    store["variant"].save(update_fields=["stock"])
    r = client.post(
        "/api/v1/orders/",
        {"address_id": store["address"].id, "coupon_code": "SAVE10"},
        format="json",
    )
    assert r.status_code == 400
    assert "Only 0 left in stock" in r.json()["detail"]
    assert Order.objects.count() == 0
    coupon.refresh_from_db()
    assert coupon.used_count == 0
    assert client.get("/api/v1/cart/").json()["item_count"] == 1


def test_checkout_other_users_address_404(store):
    other_address = Address.objects.create(
        user=store["other"],
        label="Home",
        recipient_name="B",
        phone="01712345678",
        division="Dhaka",
        district="Dhaka",
        upazila="Dhanmondi",
        details="House 9",
    )
    client = APIClient()
    client.force_authenticate(user=store["user"])
    add_to_cart(store["user"], store["variant"], 1)
    r = client.post("/api/v1/orders/", {"address_id": other_address.id}, format="json")
    assert r.status_code == 404
    assert Order.objects.count() == 0


def test_cancel_order_endpoint_restores_stock(store):
    client = APIClient()
    client.force_authenticate(user=store["user"])
    add_to_cart(store["user"], store["variant"], 2)
    created = client.post(
        "/api/v1/orders/", {"address_id": store["address"].id}, format="json"
    ).json()
    store["variant"].refresh_from_db()
    assert store["variant"].stock == 8
    r = client.post(f"/api/v1/orders/{created['order_number']}/cancel/")
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"
    store["variant"].refresh_from_db()
    assert store["variant"].stock == 10
    assert (
        StockMovement.objects.filter(variant=store["variant"], reason="return", delta=2).count()
        == 1
    )
    assert client.post(f"/api/v1/orders/{created['order_number']}/cancel/").status_code == 400


@pytest.mark.django_db(transaction=True)
def test_parallel_checkout_last_unit_only_one_succeeds(store):
    variant = store["variant"]
    variant.stock = 1
    variant.save(update_fields=["stock"])
    users = []
    for i in range(2):
        user = User.objects.create_user(
            email=f"race{i}@example.com", password=PASSWORD, full_name="R"
        )
        add_to_cart(user, variant, 1)
        users.append(user)
    barrier = threading.Barrier(2)

    def checkout(user):
        barrier.wait()
        try:
            u = User.objects.get(pk=user.pk)
            addr = Address.objects.get(pk=store["address"].pk)
            order = create_order_from_cart(u, addr)
            return ("ok", order.order_number)
        except Exception as exc:  # noqa: BLE001
            return ("err", exc)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(checkout, users))
    oks = [r for r in results if r[0] == "ok"]
    errs = [r for r in results if r[0] == "err"]
    assert len(oks) == 1 and len(errs) == 1
    assert errs[0][1].__class__.__name__ == "InsufficientStock"
    assert Order.objects.count() == 1
    variant.refresh_from_db()
    assert variant.stock == 0


@pytest.mark.django_db(transaction=True)
def test_parallel_coupon_max_uses_one_only_one_succeeds(store, coupon):
    coupon.max_uses = 1
    coupon.used_count = 0
    coupon.save(update_fields=["max_uses", "used_count"])
    users = []
    for i in range(2):
        user = User.objects.create_user(
            email=f"couponrace{i}@example.com", password=PASSWORD, full_name="R"
        )
        add_to_cart(user, store["variant"], 1)
        users.append(user)
    barrier = threading.Barrier(2)

    def checkout(user):
        barrier.wait()
        try:
            u = User.objects.get(pk=user.pk)
            addr = Address.objects.get(pk=store["address"].pk)
            order = create_order_from_cart(u, addr, coupon_code="SAVE10")
            return ("ok", order.order_number)
        except Exception as exc:  # noqa: BLE001
            return ("err", exc)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(checkout, users))
    oks = [r for r in results if r[0] == "ok"]
    errs = [r for r in results if r[0] == "err"]
    assert len(oks) == 1 and len(errs) == 1
    assert errs[0][1].__class__.__name__ == "CouponError"
    assert Order.objects.count() == 1
    coupon.refresh_from_db()
    assert coupon.used_count == 1
    store["variant"].refresh_from_db()
    assert store["variant"].stock == 9


def test_checkout_emits_order_placed_on_commit_and_coupon_validate_endpoint(
    store, coupon, django_capture_on_commit_callbacks
):
    from apps.orders.signals import order_placed

    received = []
    order_placed.connect(
        lambda sender, order, **kw: received.append(order.order_number), weak=False
    )
    with django_capture_on_commit_callbacks(execute=True):
        add_to_cart(store["user"], store["variant"], 1)
        order = create_order_from_cart(store["user"], store["address"])
    assert received == [order.order_number]
    public = APIClient()
    ok = public.post(
        "/api/v1/coupons/validate/", {"code": "SAVE10", "subtotal": "1000"}, format="json"
    )
    assert (
        ok.status_code == 200 and ok.json()["valid"] is True and ok.json()["discount"] == "100.00"
    )
    bad = public.post(
        "/api/v1/coupons/validate/", {"code": "NOPE", "subtotal": "1000"}, format="json"
    )
    assert bad.status_code == 400
