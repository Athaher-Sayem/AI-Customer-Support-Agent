from .base import PaymentGateway, PaymentInitiation


class CashOnDeliveryGateway(PaymentGateway):
    name = "cod"

    def initiate(self, order, *, callback_url: str) -> PaymentInitiation:
        return PaymentInitiation(
            gateway=self.name,
            payment_id=f"cod-{order.order_number}",
            redirect_url=None,
            raw={"order_number": order.order_number, "method": "cod"},
        )

    def verify_webhook_signature(self, headers, body: bytes) -> bool:
        return False

    def parse_webhook(self, headers, body: bytes):
        raise NotImplementedError("Cash on delivery has no webhook")
