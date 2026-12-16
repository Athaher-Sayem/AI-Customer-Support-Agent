import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.urls import reverse
from unfold.admin import ModelAdmin as UnfoldModelAdmin

from apps.accounts.models import Address, User
from apps.cart.models import Cart, CartItem, WishlistItem
from apps.catalog.models import (
    Brand,
    Category,
    Product,
    ProductImage,
    ProductVariant,
    StockMovement,
)
from apps.orders.models import (
    Coupon,
    Order,
    OrderItem,
    OrderSequence,
    OrderStatusHistory,
    ShippingZone,
)
from apps.payments.models import Payment
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db

ALL_MODELS = [
    User,
    Address,
    Category,
    Brand,
    Product,
    ProductVariant,
    ProductImage,
    StockMovement,
    Cart,
    CartItem,
    WishlistItem,
    Coupon,
    ShippingZone,
    Order,
    OrderItem,
    OrderStatusHistory,
    OrderSequence,
    Payment,
    Review,
]


def test_every_store_model_is_registered_with_unfold():
    for model in ALL_MODELS:
        assert model in admin.site._registry, f"{model} not registered"
        assert isinstance(admin.site._registry[model], UnfoldModelAdmin), model
        ma = admin.site._registry[model]
        assert ma.list_display
        assert ma.search_fields or model in (StockMovement, OrderSequence)


def test_admin_pages_return_200_for_superuser(client):
    User = get_user_model()
    admin_user = User.objects.create_superuser(
        email="admin@example.com", password="V7t!qR2mZx9#", full_name="Admin"
    )
    client.force_login(admin_user)
    assert client.get(reverse("admin:index")).status_code == 200
    for model in ALL_MODELS:
        url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")
        assert client.get(url).status_code == 200, url
    order_add = reverse("admin:orders_order_add")
    assert client.get(order_add).status_code == 200


def test_anonymous_admin_redirects_to_login(client):
    r = client.get(reverse("admin:index"))
    assert r.status_code == 302
    assert "/admin/login/" in r.url


def test_unfold_brand_configured(settings):
    assert settings.UNFOLD["SITE_TITLE"] == "AI Customer Support Agent"
    assert "primary" in settings.UNFOLD["COLORS"]
