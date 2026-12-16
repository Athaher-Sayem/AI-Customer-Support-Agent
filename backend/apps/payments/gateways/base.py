import hashlib
import hmac
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping


@dataclass(frozen=True)
class PaymentInitiation:
    gateway: str
    payment_id: str
    redirect_url: str | None
    raw: dict


@dataclass(frozen=True)
class PaymentResult:
    order_number: str
    success: bool
    transaction_id: str
    amount: Decimal
    status: str
    raw: dict


class UnknownGateway(Exception):
    pass


def compute_webhook_signature(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_hmac_signature(headers: Mapping[str, str], body: bytes, secret: str) -> bool:
    if not secret:
        return False
    provided = headers.get("X-Signature") or headers.get("x-signature") or ""
    expected = compute_webhook_signature(body, secret)
    return bool(provided) and hmac.compare_digest(provided, expected)


def parse_normalized_webhook(body: bytes) -> PaymentResult:
    """Parse our normalized sandbox webhook payload.

    Expected JSON: {"order_number", "amount", "transaction_id", "status": "success"|"failed"}.
    """
    import json
    from decimal import InvalidOperation

    try:
        payload = json.loads(body.decode("utf-8"))
        order_number = str(payload["order_number"])
        amount = Decimal(str(payload["amount"]))
        transaction_id = str(payload["transaction_id"])
        raw_status = str(payload["status"]).lower()
    except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid webhook payload") from exc
    if raw_status not in {"success", "failed"}:
        raise ValueError("Invalid webhook status")
    return PaymentResult(
        order_number=order_number,
        success=raw_status == "success",
        transaction_id=transaction_id,
        amount=amount,
        status=raw_status,
        raw=payload,
    )


class PaymentGateway(ABC):
    name: str

    @abstractmethod
    def initiate(self, order, *, callback_url: str) -> PaymentInitiation: ...

    @abstractmethod
    def verify_webhook_signature(self, headers: Mapping[str, str], body: bytes) -> bool: ...

    @abstractmethod
    def parse_webhook(self, headers: Mapping[str, str], body: bytes) -> PaymentResult: ...
