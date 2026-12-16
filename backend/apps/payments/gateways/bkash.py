"""SANDBOX ONLY bKash tokenized checkout adapter.

Read the official bKash sandbox docs before pointing this at a live account.
Endpoints and credentials come from environment variables; requests use httpx
with an injectable transport so tests never touch the network.
"""

import httpx
from django.conf import settings

from .base import (
    PaymentGateway,
    PaymentInitiation,
    parse_normalized_webhook,
    verify_hmac_signature,
)


class BkashSandboxError(Exception):
    pass


class BkashSandboxGateway(PaymentGateway):
    """SANDBOX ONLY — bKash tokenized checkout adapter (no real money moves)."""

    name = "bkash"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        app_key: str | None = None,
        app_secret: str | None = None,
        username: str | None = None,
        password: str | None = None,
        webhook_secret: str | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 15.0,
    ):
        self.base_url = (base_url or settings.BKASH_BASE_URL).rstrip("/")
        self.app_key = app_key if app_key is not None else settings.BKASH_APP_KEY
        self.app_secret = app_secret if app_secret is not None else settings.BKASH_APP_SECRET
        self.username = username if username is not None else settings.BKASH_USERNAME
        self.password = password if password is not None else settings.BKASH_PASSWORD
        self.webhook_secret = (
            webhook_secret if webhook_secret is not None else settings.PAYMENT_WEBHOOK_SECRET
        )
        self.transport = transport
        self.timeout = timeout

    def _client(self) -> httpx.Client:
        return httpx.Client(transport=self.transport, timeout=self.timeout)

    def _grant_token(self, client: httpx.Client) -> str:
        response = client.post(
            f"{self.base_url}/tokenized/checkout/token/grant",
            headers={
                "username": self.username,
                "password": self.password,
                "app_key": self.app_key,
                "app_secret": self.app_secret,
                "Content-Type": "application/json",
            },
            json={"app_key": self.app_key, "app_secret": self.app_secret},
        )
        response.raise_for_status()
        payload = response.json()
        token = payload.get("id_token")
        if not token:
            raise BkashSandboxError("bKash sandbox did not return id_token")
        return token

    def initiate(self, order, *, callback_url: str) -> PaymentInitiation:
        with self._client() as client:
            token = self._grant_token(client)
            response = client.post(
                f"{self.base_url}/tokenized/checkout/create",
                headers={
                    "Authorization": token,
                    "X-APP-Key": self.app_key,
                    "Content-Type": "application/json",
                },
                json={
                    "mode": "0011",
                    "payerReference": order.shipping_phone or order.user.email,
                    "callbackURL": callback_url,
                    "amount": str(order.total),
                    "currency": "BDT",
                    "intent": "sale",
                    "merchantInvoiceNumber": order.order_number,
                },
            )
            response.raise_for_status()
            payload = response.json()
        payment_id = payload.get("paymentID")
        redirect_url = payload.get("bkashURL")
        if not payment_id or not redirect_url:
            raise BkashSandboxError("bKash sandbox did not return paymentID/bkashURL")
        return PaymentInitiation(
            gateway=self.name,
            payment_id=str(payment_id),
            redirect_url=redirect_url,
            raw=payload,
        )

    def verify_webhook_signature(self, headers, body: bytes) -> bool:
        return verify_hmac_signature(headers, body, self.webhook_secret)

    def parse_webhook(self, headers, body: bytes):
        return parse_normalized_webhook(body)
