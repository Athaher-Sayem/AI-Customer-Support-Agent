from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core import mail

from apps.accounts.models import Address
from apps.cart.models import CartItem
from apps.cart.services import get_or_create_cart
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.notifications.tasks import send_order_email_task
from apps.orders.models import Order
from apps.orders.services import create_order_from_cart, transition_order_status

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
    user = User.objects.create_user(email="buyer@example.com", password=PASSWORD, full_name="Buyer")
    address = Address.objects.create(
        user=user,
        label="Home",
        recipient_name="Buyer",
        phone="01712345678",
        division="Dhaka",
        district="Dhaka",
        upazila="Dhanmondi",
        details="House 1",
        is_default=True,
    )
    cart = get_or_create_cart(user=user)
    CartItem.objects.create(cart=cart, variant=variant, quantity=2)
    return {"user": user, "variant": variant, "address": address}


def make_order(store, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        order = create_order_from_cart(store["user"], store["address"])
    return Order.objects.get(pk=order.pk)


def test_place_order_sends_one_email(store, django_capture_on_commit_callbacks):
    order = make_order(store, django_capture_on_commit_callbacks)
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert sent.to == [store["user"].email]
    assert order.order_number in sent.subject
    assert order.order_number in sent.body
    assert "৳2000.00" in sent.body
    assert "Panjabi" in sent.body


def test_status_change_sends_email_with_tracking(store, django_capture_on_commit_callbacks):
    order = make_order(store, django_capture_on_commit_callbacks)
    mail.outbox.clear()
    order.courier_name = "Pathao"
    order.tracking_number = "TRK-555"
    order.save(update_fields=["courier_name", "tracking_number"])
    with django_capture_on_commit_callbacks(execute=True):
        transition_order_status(order, "confirmed")
    assert len(mail.outbox) == 1
    body = mail.outbox[0].body
    assert "Pathao" in body and "TRK-555" in body
    assert "Confirmed" in body


def test_task_direct_runs_eager_and_missing_order_is_noop(
    store, django_capture_on_commit_callbacks
):
    order = make_order(store, django_capture_on_commit_callbacks)
    mail.outbox.clear()
    send_order_email_task.delay(order.id, "order_placed")
    assert len(mail.outbox) == 1
    mail.outbox.clear()
    send_order_email_task.delay(999999, "order_placed")
    assert len(mail.outbox) == 0
