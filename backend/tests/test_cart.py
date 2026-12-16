from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.cart.models import Cart
from apps.catalog.models import Brand, Category, Product, ProductVariant

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def catalog():
    category = Category.objects.create(name="Men", slug="men")
    brand = Brand.objects.create(name="Aarong", slug="aarong")
    product = Product.objects.create(
        category=category, brand=brand, name="Panjabi", name_bn="জামা", slug="panjabi"
    )
    v1 = ProductVariant.objects.create(
        product=product,
        size="M",
        color="White",
        sku="PAN-M",
        price=Decimal("1200"),
        sale_price=Decimal("1000"),
        stock=5,
    )
    v2 = ProductVariant.objects.create(
        product=product, size="L", color="Blue", sku="PAN-L", price=Decimal("500"), stock=2
    )
    return {"product": product, "v1": v1, "v2": v2}


def make_user(email="a@example.com"):
    return User.objects.create_user(email=email, password="V7t!qR2mZx9#", full_name="A")


@pytest.fixture
def client():
    return APIClient()


def test_add_item_totals_use_sale_price(client, catalog):
    r = client.get("/api/v1/cart/")
    assert r.status_code == 200
    key = r.json()["session_key"]
    assert key
    r = client.post(
        "/api/v1/cart/items/",
        {"variant_id": catalog["v1"].id, "quantity": 2},
        format="json",
        HTTP_X_CART_SESSION=key,
    )
    assert r.status_code == 201
    cart = client.get("/api/v1/cart/", HTTP_X_CART_SESSION=key).json()
    assert Decimal(cart["subtotal"]) == Decimal("2000.00")
    assert cart["item_count"] == 2
    item = cart["items"][0]
    assert Decimal(item["line_total"]) == Decimal("2000.00")
    assert Decimal(item["variant"]["effective_price"]) == Decimal("1000.00")
    assert item["variant"]["sku"] == "PAN-M"


def test_add_beyond_stock_400(client, catalog):
    key = client.get("/api/v1/cart/").json()["session_key"]
    r = client.post(
        "/api/v1/cart/items/",
        {"variant_id": catalog["v1"].id, "quantity": 6},
        format="json",
        HTTP_X_CART_SESSION=key,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Only 5 left in stock"
    assert (
        client.post(
            "/api/v1/cart/items/",
            {"variant_id": catalog["v1"].id, "quantity": 3},
            format="json",
            HTTP_X_CART_SESSION=key,
        ).status_code
        == 201
    )
    r2 = client.post(
        "/api/v1/cart/items/",
        {"variant_id": catalog["v1"].id, "quantity": 3},
        format="json",
        HTTP_X_CART_SESSION=key,
    )
    assert r2.status_code == 400
    assert r2.json()["detail"] == "Only 2 left in stock"


def test_patch_quantity_and_zero_deletes(client, catalog):
    key = client.get("/api/v1/cart/").json()["session_key"]
    item = client.post(
        "/api/v1/cart/items/",
        {"variant_id": catalog["v1"].id, "quantity": 1},
        format="json",
        HTTP_X_CART_SESSION=key,
    ).json()
    r = client.patch(
        f"/api/v1/cart/items/{item['id']}/", {"quantity": 3}, format="json", HTTP_X_CART_SESSION=key
    )
    assert r.status_code == 200
    assert r.json()["quantity"] == 3
    cart = client.get("/api/v1/cart/", HTTP_X_CART_SESSION=key).json()
    assert Decimal(cart["subtotal"]) == Decimal("3000.00")
    r = client.patch(
        f"/api/v1/cart/items/{item['id']}/", {"quantity": 0}, format="json", HTTP_X_CART_SESSION=key
    )
    assert r.status_code == 204
    assert client.get("/api/v1/cart/", HTTP_X_CART_SESSION=key).json()["items"] == []


def test_guest_cart_merged_on_login_capped_at_stock(client, catalog):
    key = client.get("/api/v1/cart/").json()["session_key"]
    client.post(
        "/api/v1/cart/items/",
        {"variant_id": catalog["v1"].id, "quantity": 4},
        format="json",
        HTTP_X_CART_SESSION=key,
    )
    user = make_user()
    client.force_authenticate(user=user)
    client.post(
        "/api/v1/cart/items/", {"variant_id": catalog["v1"].id, "quantity": 3}, format="json"
    )
    r = client.post("/api/v1/cart/merge/", {"session_key": key}, format="json")
    assert r.status_code == 200
    assert r.json()["items"][0]["quantity"] == 5
    assert not Cart.objects.filter(session_key=key).exists()


def test_user_cannot_touch_other_users_cart_item(client, catalog):
    user_a, user_b = make_user("a@example.com"), make_user("b@example.com")
    client.force_authenticate(user=user_a)
    item = client.post(
        "/api/v1/cart/items/", {"variant_id": catalog["v1"].id, "quantity": 1}, format="json"
    ).json()
    client.force_authenticate(user=user_b)
    assert (
        client.patch(
            f"/api/v1/cart/items/{item['id']}/", {"quantity": 2}, format="json"
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/cart/items/{item['id']}/").status_code == 404
    assert client.get("/api/v1/cart/").json()["items"] == []
    anon = APIClient()
    anon.credentials(HTTP_X_CART_SESSION="nonexistent-session")
    assert (
        anon.patch(f"/api/v1/cart/items/{item['id']}/", {"quantity": 2}, format="json").status_code
        == 404
    )


def test_wishlist_unique_requires_auth_and_toggles(client, catalog):
    assert client.get("/api/v1/wishlist/").status_code == 401
    user = make_user()
    client.force_authenticate(user=user)
    r = client.post("/api/v1/wishlist/", {"product_id": catalog["product"].id}, format="json")
    assert r.status_code == 201
    r2 = client.post("/api/v1/wishlist/", {"product_id": catalog["product"].id}, format="json")
    assert r2.status_code == 200
    listed = client.get("/api/v1/wishlist/").json()
    assert len(listed) == 1
    assert listed[0]["product"]["slug"] == "panjabi"
    assert client.delete(f"/api/v1/wishlist/{catalog['product'].id}/").status_code == 204
    assert client.get("/api/v1/wishlist/").json() == []
