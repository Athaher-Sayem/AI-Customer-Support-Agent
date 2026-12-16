import hashlib
import hmac
import json
from decimal import Decimal

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import Address
from apps.orders.models import Order
from apps.orders.services import generate_order_number
from apps.payments.gateways.base import PaymentGateway
from apps.payments.gateways.bkash import BkashSandboxGateway
from apps.payments.gateways.sslcommerz import SslcommerzSandboxGateway
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db

User = get_user_model()
PASSWORD = "V7t!qR2mZx9#"
SECRET = "whsec_test"


def make_order(total="1000.00", payment_status="unpaid"):
    user = User.objects.create_user(email="pay@example.com", password=PASSWORD, full_name="P")
    Address.objects.create(
        user=user,
        label="Home",
        recipient_name="P",
        phone="01712345678",
        division="Dhaka",
        district="Dhaka",
        upazila="Dhanmondi",
        details="House 1",
    )
    return Order.objects.create(
        order_number=generate_order_number(),
        user=user,
        payment_method="bkash",
        payment_status=payment_status,
        shipping_full_name="P",
        shipping_phone="01712345678",
        shipping_email=user.email,
        shipping_division="Dhaka",
        shipping_district="Dhaka",
        shipping_upazila="Dhanmondi",
        shipping_details="House 1",
        subtotal=Decimal(total),
        total=Decimal(total),
    )


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def webhook(client, gateway, payload, signature=None):
    body = json.dumps(payload).encode()
    sig = signature if signature is not None else sign(body)
    return client.post(
        f"/api/v1/payments/webhooks/{gateway}/",
        data=body,
        content_type="application/json",
        HTTP_X_SIGNATURE=sig,
    )


def test_cod_initiate_creates_payment_without_redirect():
    order = make_order()
    order.payment_method = "cod"
    order.save(update_fields=["payment_method"])
    client = APIClient()
    client.force_authenticate(user=order.user)
    r = client.post(
        "/api/v1/payments/initiate/",
        {"order_number": order.order_number, "gateway": "cod"},
        format="json",
    )
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["redirect_url"] is None
    assert body["gateway"] == "cod"
    payment = Payment.objects.get(pk=body["payment_id"])
    assert payment.order_id == order.id
    assert payment.status == "initiated"
    assert payment.amount == Decimal("1000.00")


@override_settings(PAYMENT_WEBHOOK_SECRET=SECRET)
def test_webhook_valid_signature_marks_paid_and_is_idempotent():
    order = make_order()
    client = APIClient()
    payload = {
        "order_number": order.order_number,
        "amount": "1000.00",
        "transaction_id": "txn_123",
        "status": "success",
    }
    r = webhook(client, "bkash", payload)
    assert r.status_code == 200, r.content
    order.refresh_from_db()
    assert order.payment_status == "paid"
    payment = Payment.objects.get(order=order, gateway="bkash")
    assert payment.status == "success"
    assert payment.transaction_id == "txn_123"
    r2 = webhook(client, "bkash", payload)
    assert r2.status_code == 200
    assert Payment.objects.filter(order=order, gateway="bkash").count() == 1


@override_settings(PAYMENT_WEBHOOK_SECRET=SECRET)
def test_webhook_bad_signature_400_no_side_effects():
    order = make_order()
    client = APIClient()
    payload = {
        "order_number": order.order_number,
        "amount": "1000.00",
        "transaction_id": "txn_123",
        "status": "success",
    }
    r = webhook(client, "bkash", payload, signature="deadbeef")
    assert r.status_code == 400
    order.refresh_from_db()
    assert order.payment_status == "unpaid"
    assert Payment.objects.count() == 0


@override_settings(PAYMENT_WEBHOOK_SECRET=SECRET)
def test_webhook_amount_mismatch_rejected():
    order = make_order()
    client = APIClient()
    payload = {
        "order_number": order.order_number,
        "amount": "999.00",
        "transaction_id": "txn_123",
        "status": "success",
    }
    r = webhook(client, "sslcommerz", payload)
    assert r.status_code == 400
    assert "Amount mismatch" in r.json()["detail"]
    order.refresh_from_db()
    assert order.payment_status == "unpaid"


def test_bkash_sandbox_initiate_parses_provider_response():
    order = make_order()
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/tokenized/checkout/token/grant"):
            return httpx.Response(200, json={"id_token": "tok_abc", "token_type": "Bearer"})
        if request.url.path.endswith("/tokenized/checkout/create"):
            return httpx.Response(
                200,
                json={
                    "paymentID": "PAY_123",
                    "bkashURL": "https://sandbox.bka.sh/checkout/PAY_123",
                    "statusCode": "0000",
                },
            )
        return httpx.Response(404)

    gateway = BkashSandboxGateway(
        base_url="https://sandbox.bka.example",
        app_key="app_key_x",
        app_secret="app_secret_x",
        username="user_x",
        password="pass_x",
        webhook_secret=SECRET,
        transport=httpx.MockTransport(handler),
    )
    assert isinstance(gateway, PaymentGateway)
    init = gateway.initiate(order, callback_url="https://shop.example/cb")
    assert init.gateway == "bkash"
    assert init.payment_id == "PAY_123"
    assert init.redirect_url == "https://sandbox.bka.sh/checkout/PAY_123"
    assert len(seen) == 2
    assert seen[0].url.path.endswith("/tokenized/checkout/token/grant")
    create = seen[1]
    assert create.url.path.endswith("/tokenized/checkout/create")
    assert create.headers["authorization"] == "tok_abc"
    assert create.headers["x-app-key"] == "app_key_x"
    body = json.loads(create.content)
    assert body["amount"] == "1000.00"
    assert body["merchantInvoiceNumber"] == order.order_number
    assert body["callbackURL"] == "https://shop.example/cb"
    assert body["currency"] == "BDT"


def test_sslcommerz_sandbox_initiate_parses_provider_response():
    order = make_order()
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "status": "SUCCESS",
                "GatewayPageURL": "https://sandbox.sslcommerz.example/pay/S1",
                "sessionkey": "S1",
            },
        )

    gateway = SslcommerzSandboxGateway(
        base_url="https://sandbox.sslcommerz.example",
        store_id="store_x",
        store_password="pass_x",
        webhook_secret=SECRET,
        transport=httpx.MockTransport(handler),
    )
    init = gateway.initiate(order, callback_url="https://shop.example/cb")
    assert init.gateway == "sslcommerz"
    assert init.redirect_url == "https://sandbox.sslcommerz.example/pay/S1"
    assert init.payment_id == "S1"
    assert len(seen) == 1
    assert seen[0].url.path.endswith("/gwprocess/v4/api.php")
    form = httpx.QueryParams(seen[0].content.decode())
    assert form["tran_id"] == order.order_number
    assert form["store_id"] == "store_x"
    assert form["total_amount"] == "1000.00"
    assert form["currency"] == "BDT"
    assert form["success_url"] == "https://shop.example/cb"


def test_initiate_permissions_and_validation():
    order = make_order()
    other = User.objects.create_user(email="other@example.com", password=PASSWORD, full_name="O")
    client = APIClient()
    client.force_authenticate(user=other)
    assert (
        client.post(
            "/api/v1/payments/initiate/",
            {"order_number": order.order_number, "gateway": "cod"},
            format="json",
        ).status_code
        == 404
    )
    client.force_authenticate(user=order.user)
    assert (
        client.post(
            "/api/v1/payments/initiate/",
            {"order_number": order.order_number, "gateway": "nope"},
            format="json",
        ).status_code
        == 400
    )
    order.payment_status = "paid"
    order.save(update_fields=["payment_status"])
    assert (
        client.post(
            "/api/v1/payments/initiate/",
            {"order_number": order.order_number, "gateway": "cod"},
            format="json",
        ).status_code
        == 400
    )
