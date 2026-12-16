from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.orders.models import Order, OrderItem
from apps.orders.services import generate_order_number
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db

User = get_user_model()
PASSWORD = "V7t!qR2mZx9#"


@pytest.fixture
def store():
    category = Category.objects.create(name="Men", slug="men")
    brand = Brand.objects.create(name="Aarong", slug="aarong")
    product = Product.objects.create(
        category=category, brand=brand, name="Panjabi", name_bn="জামা", slug="panjabi"
    )
    variant = ProductVariant.objects.create(
        product=product, size="M", color="White", sku="PAN-M", price=Decimal("1000"), stock=10
    )
    buyer = User.objects.create_user(
        email="buyer@example.com", password=PASSWORD, full_name="Buyer"
    )
    other = User.objects.create_user(
        email="other@example.com", password=PASSWORD, full_name="Other"
    )

    def make_item(user, status):
        order = Order.objects.create(
            order_number=generate_order_number(),
            user=user,
            status=status,
            shipping_full_name="X",
            shipping_phone="01712345678",
            shipping_email=user.email,
            shipping_division="Dhaka",
            shipping_district="Dhaka",
            shipping_details="House 1",
        )
        return OrderItem.objects.create(
            order=order,
            variant=variant,
            product_name=product.name,
            sku=variant.sku,
            quantity=1,
            unit_price=Decimal("1000"),
            line_total=Decimal("1000"),
        )

    delivered_item = make_item(buyer, "delivered")
    pending_item = make_item(other, "pending")
    return {
        "product": product,
        "variant": variant,
        "buyer": buyer,
        "other": other,
        "delivered_item": delivered_item,
        "pending_item": pending_item,
    }


def auth(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def post_review(client, slug, **body):
    return client.post(f"/api/v1/products/{slug}/reviews/", body, format="json")


def test_review_requires_delivered_purchase(store):
    client = auth(store["other"])
    r = post_review(
        client, "panjabi", rating=5, text="Great", order_item_id=store["pending_item"].id
    )
    assert r.status_code == 403


def test_review_other_user_order_item_403(store):
    client = auth(store["other"])
    r = post_review(
        client, "panjabi", rating=4, text="Sneaky", order_item_id=store["delivered_item"].id
    )
    assert r.status_code == 403
    assert Review.objects.count() == 0


def test_duplicate_review_and_wrong_product_400(store):
    category2 = Category.objects.create(name="Women", slug="women")
    Product.objects.create(category=category2, name="Saree", slug="saree")
    client = auth(store["buyer"])
    wrong = post_review(
        client, "saree", rating=5, text="Wrong", order_item_id=store["delivered_item"].id
    )
    assert wrong.status_code == 400
    ok = post_review(
        client, "panjabi", rating=5, text="ভালো", order_item_id=store["delivered_item"].id
    )
    assert ok.status_code == 201
    dup = post_review(
        client, "panjabi", rating=4, text="Again", order_item_id=store["delivered_item"].id
    )
    assert dup.status_code == 400
    assert Review.objects.count() == 1


def test_rating_bounds_400_and_aggregates_on_product(store):
    client = auth(store["buyer"])
    assert (
        post_review(
            client, "panjabi", rating=6, text="x", order_item_id=store["delivered_item"].id
        ).status_code
        == 400
    )
    assert (
        post_review(
            client, "panjabi", rating=0, text="x", order_item_id=store["delivered_item"].id
        ).status_code
        == 400
    )
    assert (
        post_review(
            client, "panjabi", rating=5, text="ভালো", order_item_id=store["delivered_item"].id
        ).status_code
        == 201
    )
    Review.objects.create(
        product=store["product"],
        user=store["other"],
        order_item=store["pending_item"],
        rating=4,
        text="Good",
    )
    detail = APIClient().get("/api/v1/products/panjabi/").json()
    assert detail["rating_count"] == 2
    assert detail["rating_avg"] == pytest.approx(4.5)
    listed = APIClient().get("/api/v1/products/").json()["results"][0]
    assert listed["rating_count"] == 2 and listed["rating_avg"] == pytest.approx(4.5)
    reviews = APIClient().get("/api/v1/products/panjabi/reviews/").json()
    assert len(reviews) == 2
