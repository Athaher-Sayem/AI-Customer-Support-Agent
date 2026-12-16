"""SANDBOX ONLY SSLCommerz adapter.

Read the official SSLCommerz sandbox docs before using real credentials.
Endpoint and credentials come from environment variables; httpx transport is
injectable so tests never touch the network.
"""

import httpx
from django.conf import settings

from .base import (
    PaymentGateway,
    PaymentInitiation,
    parse_normalized_webhook,
    verify_hmac_signature,
)


class SslcommerzSandboxError(Exception):
    pass


class SslcommerzSandboxGateway(PaymentGateway):
    """SANDBOX ONLY — SSLCommerz hosted checkout adapter (no real money moves)."""

    name = "sslcommerz"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        store_id: str | None = None,
        store_password: str | None = None,
        webhook_secret: str | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 15.0,
    ):
        self.base_url = (base_url or settings.SSLCOMMERZ_BASE_URL).rstrip("/")
        self.store_id = store_id if store_id is not None else settings.SSLCOMMERZ_STORE_ID
        self.store_password = (
            store_password if store_password is not None else settings.SSLCOMMERZ_STORE_PASSWORD
        )
        self.webhook_secret = (
            webhook_secret if webhook_secret is not None else settings.PAYMENT_WEBHOOK_SECRET
        )
        self.transport = transport
        self.timeout = timeout

    def initiate(self, order, *, callback_url: str) -> PaymentInitiation:
        form = {
            "store_id": self.store_id,
            "store_passwd": self.store_password,
            "total_amount": str(order.total),
            "currency": "BDT",
            "tran_id": order.order_number,
            "success_url": callback_url,
            "fail_url": callback_url,
            "cancel_url": callback_url,
            "cus_name": order.shipping_full_name,
            "cus_email": order.shipping_email or order.user.email,
            "cus_phone": order.shipping_phone,
            "cus_add1": order.shipping_details,
            "cus_city": order.shipping_district,
            "shipping_method": "NO",
            "product_name": f"Order {order.order_number}",
            "num_of_item": str(order.items.count() or 1),
        }
        with httpx.Client(transport=self.transport, timeout=self.timeout) as client:
            response = client.post(f"{self.base_url}/gwprocess/v4/api.php", data=form)
            response.raise_for_status()
            payload = response.json()
        if payload.get("status") != "SUCCESS" or not payload.get("GatewayPageURL"):
            raise SslcommerzSandboxError("SSLCommerz sandbox did not return a GatewayPageURL")
        session_key = str(payload.get("sessionkey") or order.order_number)
        return PaymentInitiation(
            gateway=self.name,
            payment_id=session_key,
            redirect_url=payload["GatewayPageURL"],
            raw=payload,
        )

    def verify_webhook_signature(self, headers, body: bytes) -> bool:
        return verify_hmac_signature(headers, body, self.webhook_secret)

    def parse_webhook(self, headers, body: bytes):
        return parse_normalized_webhook(body)
