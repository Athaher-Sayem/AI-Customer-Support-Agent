from .base import UnknownGateway
from .bkash import BkashSandboxGateway
from .cod import CashOnDeliveryGateway
from .sslcommerz import SslcommerzSandboxGateway


def get_gateway(name: str):
    gateways = {
        "cod": CashOnDeliveryGateway,
        "bkash": BkashSandboxGateway,
        "sslcommerz": SslcommerzSandboxGateway,
    }
    gateway_cls = gateways.get(name)
    if gateway_cls is None:
        raise UnknownGateway(name)
    return gateway_cls()
